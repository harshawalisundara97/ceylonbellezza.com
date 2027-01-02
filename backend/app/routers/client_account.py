"""Accounts for clients. They have no password: a link sent to their email address signs them in."""

import uuid
from datetime import timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import audit, personal_data
from app.auth.dependencies import oauth2_scheme
from app.auth.security import create_access_token, decode_access_token
from app.booking_link import token_for
from app.database import get_db
from app.account_emails import send_client_sign_in
from app.models import Booking, Client, ClientPackage, ClientRecordKey, Salon, Service, client_favourites
from app.models.booking import with_services
from app.rate_limit import CLIENT_LINK_PER_ADDRESS, CLIENT_LINK_PER_EMAIL, client_address, enforce
from app.routers.public import salon_summaries
from app.schemas.client import (
    ClientHistory, ClientHistoryItem, ClientRead, ClientSession, ClientSignInRequest, SignInLinkRequest,
)
from app.schemas.public import PublicSalonSummary

router = APIRouter(prefix="/client", tags=["client account"])

LINK_LIFETIME = timedelta(minutes=30)
SESSION_LIFETIME = timedelta(days=30)
LINK_USE = "client-sign-in"


def get_client(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Client:
    try:
        claims = decode_access_token(token or "")
        client = db.get(Client, uuid.UUID(claims["sub"])) if claims.get("role") == "client" else None
    except (jwt.InvalidTokenError, ValueError):
        client = None
    if client is None or client.session_version != claims["sv"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in again.")
    return client


@router.post("/sign-in-link", status_code=status.HTTP_202_ACCEPTED)
def send_sign_in_link(payload: SignInLinkRequest, request: Request, db: Session = Depends(get_db)):
    """Everyone gets a link, known or not, so the answer says nothing about who has an account."""
    email = payload.email.lower()
    message = "Too many requests. Please wait an hour and try again."
    enforce(db, CLIENT_LINK_PER_ADDRESS, client_address(request), message=message)
    enforce(db, CLIENT_LINK_PER_EMAIL, email, message=message)
    used = db.query(Client.sign_ins).filter(Client.email == email).scalar() or 0
    token = create_access_token({"sub": email, "n": used, "use": LINK_USE}, lifetime=LINK_LIFETIME)
    if not send_client_sign_in(db, email, token):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="We couldn't send the email. Please try again later."
        )
    db.commit()
    return {"detail": "We've sent you a link."}


@router.post("/sign-in", response_model=ClientSession)
def sign_in(payload: ClientSignInRequest, db: Session = Depends(get_db)):
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="This link has expired or was already used. Please ask for a new one."
    )
    try:
        claims = decode_access_token(payload.token)
    except jwt.InvalidTokenError:
        raise invalid
    if claims.get("use") != LINK_USE:
        raise invalid
    # The account is only made now that the address is proven.
    db.execute(insert(Client).values(email=claims["sub"]).on_conflict_do_nothing(index_elements=[Client.email]))
    # Locked, so the same link used twice at once works only once.
    client = db.query(Client).filter(Client.email == claims["sub"]).with_for_update().populate_existing().one()
    if client.sign_ins != claims["n"]:
        db.rollback()
        raise invalid
    client.sign_ins += 1
    db.commit()
    session = {"sub": str(client.id), "sv": client.session_version, "role": "client"}
    return ClientSession(access_token=create_access_token(session, lifetime=SESSION_LIFETIME))


@router.post("/end-sessions", status_code=status.HTTP_204_NO_CONTENT)
def end_sessions(client: Client = Depends(get_client), db: Session = Depends(get_db)):
    """Signs this client out on every device."""
    client.session_version += 1
    db.commit()


@router.get("/me", response_model=ClientRead)
def read_me(client: Client = Depends(get_client)):
    return ClientRead(email=client.email)


@router.get("/export")
def export_my_data(client: Client = Depends(get_client), db: Session = Depends(get_db)):
    """Everything held under this email address, except the notes a salon keeps: those are the salon's to give."""
    records = select(ClientRecordKey.record_id).where(ClientRecordKey.key == client.email)
    return {
        "email": client.email,
        "account_created": client.created_at,
        "favourite_salons": [salon.name for salon in list_favourites(client, db)],
        "bookings": personal_data.booking_details(db, func.lower(Booking.customer_email) == client.email),
        "packages": personal_data.package_details(db, ClientPackage.client_record_id.in_(records)),
    }


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_data(client: Client = Depends(get_client), db: Session = Depends(get_db)):
    me = {"role": "client", "id": str(client.id), "email": ""}  # the log never names clients
    try:
        salons = personal_data.erase_client(db, client)
    except personal_data.UpcomingBookings:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have an upcoming booking. Cancel it first, or delete your data after your visit.",
        )
    for salon_id in salons or [None]:
        audit.record(db, me, "client.erased", "Client record", salon_id=salon_id)
    db.commit()


@router.get("/bookings", response_model=ClientHistory)
def list_bookings(
    skip: int = Query(default=0, ge=0, le=100_000),
    limit: int = Query(default=20, ge=1, le=100),
    client: Client = Depends(get_client),
    db: Session = Depends(get_db),
):
    """Every booking made with this email address, signed in or not. Latest appointment first."""
    query = (
        db.query(Booking, Salon.name)
        .options(*with_services())
        .join(Salon, Salon.id == Booking.salon_id)
        .filter(func.lower(Booking.customer_email) == client.email)
    )
    rows = query.order_by(Booking.scheduled_at.desc(), Booking.id).offset(skip).limit(limit)
    return ClientHistory(
        bookings=[
            ClientHistoryItem(
                reference=booking.reference, status=booking.status, salon_name=salon_name, service_name=booking.service_name,
                scheduled_at=booking.scheduled_at, price=booking.price, token=token_for(booking.id),
            )
            for booking, salon_name in rows
        ],
        total=query.count(),
    )


@router.get("/favourites", response_model=list[PublicSalonSummary])
def list_favourites(client: Client = Depends(get_client), db: Session = Depends(get_db)):
    chosen = db.query(client_favourites.c.salon_id).filter(client_favourites.c.client_id == client.id)
    return salon_summaries(db, Salon.id.in_(chosen))


@router.put("/favourites/{slug}", status_code=status.HTTP_204_NO_CONTENT)
def add_favourite(slug: str, client: Client = Depends(get_client), db: Session = Depends(get_db)):
    salon_id = db.query(Salon.id).filter(Salon.slug == slug, Salon.status == "active").scalar()
    if salon_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salon not found")
    db.execute(insert(client_favourites).values(client_id=client.id, salon_id=salon_id).on_conflict_do_nothing())
    db.commit()


@router.delete("/favourites/{slug}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favourite(slug: str, client: Client = Depends(get_client), db: Session = Depends(get_db)):
    salon_id = db.query(Salon.id).filter(Salon.slug == slug).scalar()
    db.execute(
        delete(client_favourites).where(client_favourites.c.client_id == client.id, client_favourites.c.salon_id == salon_id)
    )
    db.commit()
