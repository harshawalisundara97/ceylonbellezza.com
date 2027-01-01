"""Limits the online bookings one person can have waiting for an answer.

Each holds a time nobody else can book, so without a limit one visitor could fill a
calendar. Whoever uses a new phone number and email each time is only held back by the
limit for each network address.
"""

import re
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.orm import Session

from app.models import Booking, Salon
from app.models.booking import PHONE_DIGITS

PER_SALON = 3
OVERALL = 6


def _phone_digits(phone: str) -> str:
    """077 123 4567, +94 77 123 4567 and +94 (0)77 123 4567 end in the same nine digits. Same as PHONE_DIGITS."""
    return re.sub(r"[^0-9]", "", phone)[-9:]


def hold(db: Session, phone: str, email: str) -> None:
    """Make other bookings by this person wait, at any salon. Call it before locking the salon, or two requests can block each other."""
    for key in sorted((f"booking-phone:{_phone_digits(phone)}", f"booking-email:{email.lower()}")):
        db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))


def ensure_room(db: Session, salon: Salon, phone: str, email: str) -> None:
    waiting = (
        db.query(func.count(), func.count().filter(Booking.salon_id == salon.id))
        .filter(
            Booking.status == literal_column("'pending'"),  # written out, so the index on waiting bookings is used
            Booking.scheduled_at > datetime.now(timezone.utc),
            or_(literal_column(PHONE_DIGITS) == _phone_digits(phone), func.lower(Booking.customer_email) == email.lower()),
        )
        .one()
    )
    overall, here = waiting
    if here >= PER_SALON:
        where = f"{here} bookings at {salon.name}"
    elif overall >= OVERALL:
        where = f"{overall} bookings"
    else:
        return
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"This phone number or email already has {where} waiting for an answer. "
        "Please wait for the answer, cancel one you don't need, or call the salon.",
    )
