"""The rules that decide whether an appointment can be made.

Every route that creates, moves or reopens a booking goes through here.
"""

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import Booking, Salon


# How far ahead clients can book.
BOOKING_HORIZON_DAYS = 90
# How long ago an appointment may have started when the salon enters it, for people who walk in.
WALK_IN_GRACE = timedelta(hours=1)

# What a booking's status can change to. "completed" and "no_show" also need its start to have passed.
STATUS_CHANGES = {
    "pending": {"confirmed", "cancelled", "completed", "no_show"},
    "confirmed": {"cancelled", "completed", "no_show"},
    "completed": {"confirmed", "no_show"},
    "no_show": {"confirmed", "completed"},
    "cancelled": {"pending", "confirmed"},
}


class InvalidTime(Exception):
    """The requested time can never be booked. The message is safe to show to clients."""


class SlotUnavailable(Exception):
    """The requested time cannot be booked. The message is safe to show to clients."""


class StatusChangeRefused(Exception):
    """The message is safe to show to the salon."""


def ensure_status_change(current: str, new: str, starts_at: datetime) -> None:
    if new not in STATUS_CHANGES[current]:
        raise StatusChangeRefused(f"A {current.replace('_', '-')} booking can't be changed to {new.replace('_', '-')}.")
    if new in ("completed", "no_show") and starts_at > datetime.now(timezone.utc):
        raise StatusChangeRefused("This appointment hasn't started yet.")


def ensure_sensible_time(starts_at: datetime, now: datetime | None = None, grace: timedelta = timedelta()) -> None:
    now = now or datetime.now(timezone.utc)
    if starts_at <= now - grace:
        raise InvalidTime("That time has already passed. Please choose a later one.")
    if starts_at > now + timedelta(days=BOOKING_HORIZON_DAYS):
        raise InvalidTime(f"You can book up to {BOOKING_HORIZON_DAYS} days ahead.")
    if starts_at.second or starts_at.microsecond:
        raise InvalidTime("Appointments start on a whole minute.")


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
