"""The rules that decide whether an appointment can be made.

Every route that creates, moves or reopens a booking goes through here.
"""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Booking, Salon


class SlotUnavailable(Exception):
    """The requested time cannot be booked. The message is safe to show to clients."""


def lock_salon(db: Session, salon_id: uuid.UUID) -> None:
    """Make other bookings for this salon wait until this transaction ends.

    Call it before checking for conflicts. Without it, two requests can both
    see a free slot and both take it.
    """
    db.query(Salon.id).filter(Salon.id == salon_id).with_for_update(key_share=True).one()


def ensure_staff_free(
    db: Session,
    staff_id: uuid.UUID,
    starts_at: datetime,
    ends_at: datetime,
    ignore_booking_id: uuid.UUID | None = None,
) -> None:
    clash = db.query(Booking.id).filter(
        Booking.staff_id == staff_id,
        Booking.status != "cancelled",
        Booking.scheduled_at < ends_at,
        Booking.ends_at > starts_at,
    )
    if ignore_booking_id is not None:
        clash = clash.filter(Booking.id != ignore_booking_id)
    if clash.first() is not None:
        raise SlotUnavailable("This stylist is already booked at that time. Please choose another time.")
