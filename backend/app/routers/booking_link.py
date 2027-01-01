"""A salon's links for its poster and its pages elsewhere, each with its own count."""

import uuid
from datetime import timedelta
from typing import get_args

import segno
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import localtime
from app.auth.dependencies import get_current_salon_admin
from app.database import get_db
from app.email import site_link
from app.models import LinkOpens, Salon
from app.rate_limit import LINK_OPENED, client_address, enforce
from app.schemas.booking_link import BookingLink, BookingLinkKit, LinkOpened, Source

router = APIRouter(tags=["booking link"])

DAYS_SHOWN = 30


@router.post("/salons/{slug}/opens", status_code=status.HTTP_204_NO_CONTENT)
def count_opening(slug: str, payload: LinkOpened, request: Request, db: Session = Depends(get_db)):
    """Sent by the salon's page in the browser, so programs that only look at links are not counted."""
    enforce(db, LINK_OPENED, client_address(request), slug)
    salon_id = db.query(Salon.id).filter(Salon.slug == slug, Salon.status == "active").scalar()
    if salon_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salon not found")
    row = insert(LinkOpens).values(salon_id=salon_id, day=localtime.today(), source=payload.source, count=1)
    db.execute(row.on_conflict_do_update(constraint=LinkOpens.__table__.primary_key, set_={"count": LinkOpens.count + 1}))
    db.commit()


@router.get("/dashboard/booking-link", response_model=BookingLinkKit)
def read_kit(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    opened = dict(
        db.query(LinkOpens.source, func.sum(LinkOpens.count))
        .filter(LinkOpens.salon_id == salon.id, LinkOpens.day > localtime.today() - timedelta(days=DAYS_SHOWN))
        .group_by(LinkOpens.source)
        .all()
    )
    links = [
        BookingLink(source=source, address=site_link(f"/b/{salon.slug}/{source}"), opened=opened.get(source, 0)) for source in get_args(Source)
    ]
    # "m" still reads with a seventh of the code dirty or torn, as happens on a wall.
    code = segno.make(links[0].address, error="m", micro=False)
    return BookingLinkKit(
        works=salon.status == "active" and salon.has_module("booking"),
        links=links,
        code_svg=code.svg_data_uri(scale=10, border=4, light="#fff"),
        code_png=code.png_data_uri(scale=20, border=4, light="#fff"),
    )
