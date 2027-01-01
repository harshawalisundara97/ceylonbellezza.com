"""The rules that decide whether an appointment can be made.

Every route that creates, moves or reopens a booking goes through here.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.localtime import today
from app.models import Booking, Salon


# How far ahead a salon can book for its clients, or further if they can themselves.
BOOKING_HORIZON_DAYS = 90
# The most a salon can choose.
MOST_DAYS_AHEAD = 365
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


@dataclass(frozen=True)
class TimeLimits:
    """When an appointment may start, seen from now. Offered times and accepted times both come from here."""

    notice: timedelta
    days_ahead: int

    def allow(self, starts_at: datetime, now: datetime) -> bool:
        return now + self.notice < starts_at <= now + timedelta(days=self.days_ahead)

    @property
    def last_day(self) -> date:
        return today() + timedelta(days=self.days_ahead)


def client_limits(salon: Salon) -> TimeLimits:
    return TimeLimits(timedelta(hours=salon.booking_notice_hours), salon.booking_days_ahead)


def salon_limits(salon: Salon) -> TimeLimits:
    """For bookings the salon enters itself. Someone may have walked in a while ago."""
    return TimeLimits(-WALK_IN_GRACE, max(BOOKING_HORIZON_DAYS, salon.booking_days_ahead))


def set_first_status(booking: Booking, salon: Salon) -> None:
    """For a time the client has just chosen online: confirmed at once, or waiting for the salon. Call it with the salon locked."""
    booking.requested_at = func.clock_timestamp()  # with the lock, later bookings always get a later time
    booking.confirmed_automatically = salon.confirms_automatically
    booking.status = "confirmed" if salon.confirms_automatically else "pending"


def change_until(booking: Booking, salon: Salon) -> datetime:
    """Until when the client can cancel or move it online."""
    return booking.scheduled_at - timedelta(hours=salon.change_notice_hours)


def ensure_allowed_time(starts_at: datetime, limits: TimeLimits) -> None:
    now = datetime.now(timezone.utc)
    if starts_at <= now + min(limits.notice, timedelta()):
        raise InvalidTime("That time has already passed. Please choose a later one.")
    if starts_at <= now + limits.notice:
        hours = round(limits.notice / timedelta(hours=1))
        raise InvalidTime(f"Please book at least {hours} {'hour' if hours == 1 else 'hours'} before the appointment.")
    if not limits.allow(starts_at, now):
        raise InvalidTime(f"You can book up to {limits.days_ahead} days ahead.")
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
