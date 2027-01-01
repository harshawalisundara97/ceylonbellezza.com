"""A salon's own clients. Stylists see the clients they have bookings with, and only those bookings."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app import audit, localtime, offers, personal_data, receipts
from app.auth.dependencies import get_current_salon_admin, get_salon_member, get_salon_owner, only_own_bookings
from app.booking_rules import lock_salon
from app.client_records import attach_missing, phone_key
from app.database import get_db
from app.models import Booking, ClientPackage, ClientRecord, ClientRecordKey, Package, Payment, Sale, SaleLine, Service, Staff
from app.schemas.booking import BookingRead, DashboardBookingRead
from app.schemas.client_record import (
    ClientBookings, ClientDetail, ClientList, ClientListItem, MergeRequest, NotesRequest, PossibleDuplicate,
)
from app.schemas.offer import ClientPackageRead, SellPackageRequest
from app.schemas.sale import SaleRead

router = APIRouter(prefix="/dashboard/clients", tags=["clients"])

NOTES_LIMIT = 5000
TARGET = "Client record"  # the log never names clients
# The same rule as phone_key, for the database.
PHONE_KEY = func.regexp_replace(func.regexp_replace(ClientRecord.phone, r"\D", "", "g"), r"^(?:00)?94(\d{9})$", r"0\1")


def _summaries(admin: dict, db: Session):
    """One row for each client. Stylists only get those with a booking they may see."""
    now = datetime.now(timezone.utc)
    completed = Booking.status == "completed"
    ahead = Booking.status.in_(("pending", "confirmed")) & (Booking.scheduled_at >= now)
    count = lambda condition: func.count(case((condition, 1)))
    query = (
        db.query(
            ClientRecord,
            count(completed).label("visits"),
            func.max(case((completed, Booking.scheduled_at))).label("last_visit"),
            func.min(case((ahead, Booking.scheduled_at))).label("next_visit"),
            func.min(Booking.scheduled_at).label("first_seen"),
            count(ahead).label("upcoming"),
            count(Booking.status == "cancelled").label("cancelled"),
            count(Booking.status == "no_show").label("no_shows"),
            func.coalesce(func.sum(case((completed, Booking.price))), 0).label("completed_value"),
        )
        .outerjoin(Booking, Booking.client_record_id == ClientRecord.id)
        .filter(ClientRecord.salon_id == uuid.UUID(admin["salon_id"]))
        .group_by(ClientRecord.id)
    )
    own = only_own_bookings(admin)
    return query if own is None else query.filter(Booking.staff_id == own)


def _summary(client_id: uuid.UUID, admin: dict, db: Session):
    row = _summaries(admin, db).filter(ClientRecord.id == client_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return row


def _item(row) -> dict:
    record = row.ClientRecord
    return {
        "id": record.id, "name": record.name, "phone": record.phone, "email": record.email,
        "visits": row.visits, "last_visit": row.last_visit, "next_visit": row.next_visit,
    }


@router.get("", response_model=ClientList)
def list_clients(
    q: str = Query(default="", max_length=100),
    sort: Literal["recent", "visits", "name"] = "recent",
    skip: int = Query(default=0, ge=0, le=1_000_000),
    limit: int = Query(default=50, ge=1, le=100),
    admin: dict = Depends(get_salon_member),
    db: Session = Depends(get_db),
):
    attach_missing(db, uuid.UUID(admin["salon_id"]))
    query = _summaries(admin, db)
    words = q.replace("\x00", "").strip()
    if words:
        matches = [ClientRecord.name.icontains(words, autoescape=True), ClientRecord.email.icontains(words, autoescape=True)]
        digits = phone_key(words)
        if len(digits) >= 3:
            matches.append(PHONE_KEY.contains(digits))
        query = query.filter(or_(*matches))
    order = {
        "recent": func.max(Booking.scheduled_at).desc().nulls_last(),  # some came from a spreadsheet
        "visits": func.count(case((Booking.status == "completed", 1))).desc(),
        "name": func.lower(ClientRecord.name),
    }[sort]
    rows = query.order_by(order, func.lower(ClientRecord.name), ClientRecord.id).offset(skip).limit(limit)
    return ClientList(clients=[ClientListItem(**_item(row)) for row in rows], total=query.count())


@router.get("/{client_id}", response_model=ClientDetail)
def read_client(client_id: uuid.UUID, admin: dict = Depends(get_salon_member), db: Session = Depends(get_db)):
    row = _summary(client_id, admin, db)
    record = row.ClientRecord
    alike = []
    if only_own_bookings(admin) is None:  # only they can merge
        alike = (
            db.query(ClientRecord)
            .filter(ClientRecord.salon_id == record.salon_id, ClientRecord.id != record.id, PHONE_KEY == phone_key(record.phone))
            .order_by(ClientRecord.name).limit(5).all()
        )
    return ClientDetail(
        **_item(row), notes=record.notes, first_seen=row.first_seen, upcoming=row.upcoming, cancelled=row.cancelled,
        no_shows=row.no_shows, completed_value=row.completed_value,
        possible_duplicates=[PossibleDuplicate.model_validate(other) for other in alike],
    )


@router.get("/{client_id}/bookings", response_model=ClientBookings)
def list_client_bookings(
    client_id: uuid.UUID,
    skip: int = Query(default=0, ge=0, le=1_000_000),
    limit: int = Query(default=20, ge=1, le=100),
    admin: dict = Depends(get_salon_member),
    db: Session = Depends(get_db),
):
    """Newest first."""
    query = (
        db.query(Booking, Service.name, Staff.name)
        .join(Service, Service.id == Booking.service_id)
        .outerjoin(Staff, Staff.id == Booking.staff_id)
        .filter(Booking.salon_id == uuid.UUID(admin["salon_id"]), Booking.client_record_id == client_id)
    )
    own = only_own_bookings(admin)
    if own is not None:
        query = query.filter(Booking.staff_id == own)
    rows = query.order_by(Booking.scheduled_at.desc(), Booking.id).offset(skip).limit(limit)
    return ClientBookings(
        bookings=[
            DashboardBookingRead(
                **BookingRead.model_validate(booking).model_dump(),
                service_name=service_name, staff_name=staff_name, client_record_id=booking.client_record_id,
            )
            for booking, service_name, staff_name in rows
        ],
        total=query.count(),
    )


@router.put("/{client_id}/notes", response_model=ClientDetail)
def save_notes(
    client_id: uuid.UUID, payload: NotesRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    record = _summary(client_id, admin, db).ClientRecord
    if record.notes != payload.notes:
        record.notes = payload.notes
        audit.record(db, admin, "client.notes", TARGET)
        db.commit()
    return read_client(client_id, admin, db)


@router.post("/{client_id}/merge", response_model=ClientDetail)
def merge_clients(
    client_id: uuid.UUID, payload: MergeRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """Moves everything of the other record here and removes it. Later bookings of either person come here."""
    lock_salon(db, uuid.UUID(admin["salon_id"]))  # no booking may join the other record meanwhile
    record = _summary(client_id, admin, db).ClientRecord
    other = _summary(payload.other_id, admin, db).ClientRecord
    if other.id == record.id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose two different clients.")
    notes = "\n\n".join(part for part in (record.notes, other.notes) if part)
    if len(notes) > NOTES_LIMIT:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Their notes are too long together. Shorten them first.")
    record.notes = notes
    db.query(Booking).filter(Booking.client_record_id == other.id).update({"client_record_id": record.id})
    db.query(ClientPackage).filter(ClientPackage.client_record_id == other.id).update({"client_record_id": record.id})
    db.query(Sale).filter(Sale.client_record_id == other.id).update({"client_record_id": record.id})
    db.query(ClientRecordKey).filter(ClientRecordKey.record_id == other.id).update({"record_id": record.id})
    db.delete(other)
    audit.record(db, admin, "client.merged", TARGET)
    db.commit()
    return read_client(client_id, admin, db)


@router.get("/{client_id}/packages", response_model=list[ClientPackageRead])
def list_client_packages(client_id: uuid.UUID, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    record = _summary(client_id, admin, db).ClientRecord
    return offers.of_client(db, record.salon_id, record.id)


@router.post("/{client_id}/packages", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
def sell_package(
    client_id: uuid.UUID, payload: SellPackageRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)
    saved = receipts.saved_before(db, salon_id, payload.request_id)
    if saved is not None:
        return saved
    record = _summary(client_id, admin, db).ClientRecord
    package = db.query(Package).filter(Package.id == payload.package_id, Package.salon_id == salon_id, ~Package.archived).first()
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found")
    sold = ClientPackage(
        id=uuid.uuid4(), salon_id=salon_id, client_record_id=record.id, name=package.name, service_id=package.service_id,
        visits=package.visits, last_day=localtime.today() + timedelta(days=package.valid_days),
    )
    db.add(sold)
    db.flush()
    return receipts.save(db, admin, Sale(
        salon_id=salon_id, request_id=payload.request_id, customer_name=record.name, sold_package_id=sold.id,
        subtotal=package.price, discount=0, total=package.price,
        lines=[SaleLine(kind="package", name=package.name, position=0, quantity=1, unit_price=package.price, amount=package.price)],
        payments=[Payment(salon_id=salon_id, kind="payment", method=payload.method, amount=package.price)],
    ))


@router.get("/{client_id}/export")
def export_client(client_id: uuid.UUID, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """For a client who asks what the salon holds about them."""
    record = _summary(client_id, admin, db).ClientRecord
    audit.record(db, admin, "client.exported", TARGET)
    db.commit()
    return {
        "name": record.name, "phone": record.phone, "email": record.email, "notes": record.notes,
        "bookings": personal_data.booking_details(db, Booking.client_record_id == record.id),
        "sales": personal_data.sale_details(db, record.id),
        "packages": personal_data.package_details(db, ClientPackage.client_record_id == record.id),
    }


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def erase_client(client_id: uuid.UUID, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    record = _summary(client_id, admin, db).ClientRecord
    try:
        personal_data.erase_client_record(db, record)
    except personal_data.UpcomingBookings:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This client has an upcoming booking. Cancel it first, or wait until it is over."
        )
    audit.record(db, admin, "client.erased", TARGET)
    db.commit()
