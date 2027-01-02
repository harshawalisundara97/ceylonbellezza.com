"""The rules that decide whether an appointment can be made.

Every route that creates, moves or reopens a booking goes through here.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, inspect
from sqlalchemy.orm import Session, object_session

from app.localtime import today
from app.models import Booking, BookingService, Salon, Service, ServiceOption


# How far ahead a salon can book for its clients, or further if they can themselves.
BOOKING_HORIZON_DAYS = 90
# The most a salon can choose.
MOST_DAYS_AHEAD = 365
# How long ago an appointment may have started when the salon enters it, for people who walk in.
WALK_IN_GRACE = timedelta(hours=1)
# The most services in one visit.
MOST_SERVICES = 5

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


@dataclass(frozen=True)
class Part:
    """One service of a visit. The next one starts when it ends. No stylist means anyone."""

    service_id: uuid.UUID
    length: timedelta
    price: Decimal
    staff_id: uuid.UUID | None = None
    option_name: str | None = None

    @classmethod
    def of(cls, service: Service, staff_id: uuid.UUID | None = None, option: ServiceOption | None = None) -> "Part":
        """Without an option, a service that has them counts as its shortest and cheapest."""
        chosen = option or service
        return cls(service.id, timedelta(minutes=chosen.duration_minutes), chosen.price, staff_id, option and option.name)


def parts_of(booking: Booking) -> list[Part]:
    """As agreed when it was booked, whatever the services cost or take now."""
    return [Part(s.service_id, s.ends_at - s.starts_at, s.price, s.staff_id, s.option_name) for s in booking.services]


def place(booking: Booking, starts_at: datetime, parts: list[Part]) -> None:
    """Give the visit this start and these services. `Schedule.assign` says whether they fit, and who does them."""
    booking.services = booking.services[: len(parts)] + [BookingService() for _ in parts[len(booking.services):]]
    booking.scheduled_at = time = starts_at
    for position, (row, part) in enumerate(zip(booking.services, parts)):
        row.salon_id, row.position = booking.salon_id, position
        row.service_id, row.staff_id, row.price, row.option_name = part.service_id, part.staff_id, part.price, part.option_name
        row.starts_at, row.ends_at = time, time + part.length
        time = row.ends_at
        if inspect(row).persistent:
            object_session(row).expire(row, ["service", "staff"])  # the names of who and what it was before
    booking.ends_at, booking.price = time, sum(part.price for part in parts)
    booking.service_id, booking.staff_id = parts[0].service_id, parts[0].staff_id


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


def ensure_staff_free(db: Session, booking: Booking) -> None:
    """Whether everyone who does part of this visit still has that time free."""
    for part in booking.services:
        if part.staff_id is None:
            continue
        clash = db.query(BookingService.id).join(Booking, Booking.id == BookingService.booking_id).filter(
            BookingService.staff_id == part.staff_id,
            BookingService.starts_at < part.ends_at,
            BookingService.ends_at > part.starts_at,
            Booking.status != "cancelled",
            Booking.id != booking.id,
        )
        if clash.first() is not None:
            raise SlotUnavailable("This stylist is already booked at that time. Please choose another time.")
