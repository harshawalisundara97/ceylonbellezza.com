"""Works out when a salon can take an appointment.

`Schedule` is the only place that knows the answer. The free-time lookup and
the booking route both ask it, so a time offered to a client is one the
booking route accepts.

The rules, all in Sri Lankan time:
- The whole appointment fits inside the salon's opening hours.
- The stylist performs the service, is working for the whole appointment and
  has nothing else on.
- A stylist with no working hours of their own follows the opening hours. If
  the salon has no opening hours, only stylists with their own hours can be
  booked.
- Nobody can be booked during their own time off or the salon's.
- Archived people are not part of the team.
- A booking without a stylist still needs someone to do it, so it uses up one
  of the people who are free. A salon without a team takes one at a time.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.booking_rules import BOOKING_HORIZON_DAYS, SlotUnavailable
from app.localtime import SALON_TZ, day_start, today
from app.models import Booking, Salon, SalonHours, Service, Staff, StaffAvailability, TimeOff
from app.schemas.booking import AvailabilityResponse, DayAvailability

SLOT_STEP = timedelta(minutes=15)
LONGEST_VISIT = timedelta(days=1)

Window = tuple[datetime, datetime]


def _window(day: date, hours: SalonHours | StaffAvailability | TimeOff) -> Window:
    return (
        datetime.combine(day, time.fromisoformat(hours.start_time), SALON_TZ),
        datetime.combine(day, time.fromisoformat(hours.end_time), SALON_TZ),
    )


def _overlap(first: list[Window], second: list[Window]) -> list[Window]:
    both = [(max(a, c), min(b, d)) for a, b in first for c, d in second]
    return sorted((start, end) for start, end in both if start < end)


class Calendars:
    """What some salons have set and booked between two days, loaded once for all of them."""

    def __init__(self, db: Session, salon_ids: list[uuid.UUID], first_day: date, last_day: date, ignore_booking_id: uuid.UUID | None = None):
        self.team: dict[uuid.UUID, list[Staff]] = defaultdict(list)
        for member in db.query(Staff).filter(Staff.salon_id.in_(salon_ids), ~Staff.archived).order_by(Staff.name, Staff.id):
            self.team[member.salon_id].append(member)
        self.opening: dict[uuid.UUID, list[SalonHours]] = defaultdict(list)
        for row in db.query(SalonHours).filter(SalonHours.salon_id.in_(salon_ids)):
            self.opening[row.salon_id].append(row)
        self.working: dict[uuid.UUID, list[StaffAvailability]] = defaultdict(list)
        working = db.query(StaffAvailability, Staff.salon_id).join(Staff, Staff.id == StaffAvailability.staff_id)
        for row, salon_id in working.filter(Staff.salon_id.in_(salon_ids), ~Staff.archived):
            self.working[salon_id].append(row)
        self.time_off: dict[uuid.UUID, list[TimeOff]] = defaultdict(list)
        for row in db.query(TimeOff).filter(
            TimeOff.salon_id.in_(salon_ids),
            TimeOff.first_day <= last_day,
            or_(TimeOff.last_day.is_(None), TimeOff.last_day >= first_day),
        ):
            self.time_off[row.salon_id].append(row)

        bookings = db.query(Booking.salon_id, Booking.staff_id, Booking.scheduled_at, Booking.ends_at).filter(
            Booking.salon_id.in_(salon_ids),
            Booking.status != "cancelled",
            Booking.scheduled_at < day_start(last_day + timedelta(days=1)),
            # No visit is this long. It lets the index skip years of past bookings.
            Booking.scheduled_at > day_start(first_day) - LONGEST_VISIT,
            Booking.ends_at > day_start(first_day),
        )
        if ignore_booking_id is not None:
            bookings = bookings.filter(Booking.id != ignore_booking_id)
        self.booked: dict[uuid.UUID, list[tuple]] = defaultdict(list)
        for salon_id, *visit in bookings:
            self.booked[salon_id].append(visit)


class Schedule:
    """Everything needed to answer for one service of a salon between two days."""

    def __init__(
        self,
        db: Session,
        salon: Salon,
        service: Service,
        first_day: date,
        last_day: date,
        ignore_booking_id: uuid.UUID | None = None,
        length: timedelta | None = None,
        calendars: Calendars | None = None,
    ):
        found = calendars or Calendars(db, [salon.id], first_day, last_day, ignore_booking_id)
        self.team = found.team[salon.id]
        self.choose(service, length)

        # Plain dicts: whether they are empty means "no hours set", so a lookup must not add keys.
        self._opening: dict[int, list] = {}
        for row in found.opening[salon.id]:
            self._opening.setdefault(row.day_of_week, []).append(row)
        self._working: dict[uuid.UUID, dict[int, list]] = {}
        for row in found.working[salon.id]:
            self._working.setdefault(row.staff_id, {}).setdefault(row.day_of_week, []).append(row)
        self._time_off = found.time_off[salon.id]
        self._known_windows: dict[tuple, list[Window]] = {}

        # By day, because every quarter hour of a day asks for them again.
        self._booked: dict[tuple[uuid.UUID | None, date], list[Window]] = defaultdict(list)
        for staff_id, start, end in found.booked[salon.id]:
            visit = (start.astimezone(SALON_TZ), end.astimezone(SALON_TZ))
            for day in {visit[0].date(), visit[1].date()}:
                self._booked[staff_id, day].append(visit)

    def choose(self, service: Service, length: timedelta | None = None) -> None:
        """Answer for this service of the salon from now on, without loading anything again."""
        self.length = length or timedelta(minutes=service.duration_minutes)
        self.qualified = [member for member in self.team if service.id in member.service_ids]

    @property
    def takes_bookings(self) -> bool:
        return bool(self._opening) or any(member.id in self._working for member in self.qualified)

    def _windows(self, member: Staff | None, day: date) -> list[Window]:
        key = (member and member.id, day)
        if key not in self._known_windows:
            self._known_windows[key] = self._work_out_windows(member, day)
        return self._known_windows[key]

    def _work_out_windows(self, member: Staff | None, day: date) -> list[Window]:
        opening = [_window(day, row) for row in self._opening.get(day.weekday(), [])]
        if member is None or member.id not in self._working:
            return opening
        working = [_window(day, row) for row in self._working[member.id].get(day.weekday(), [])]
        return _overlap(working, opening) if self._opening else working

    @property
    def fits_a_week(self) -> bool:
        """Whether this service fits the usual hours of a week, whatever is booked or off."""
        for member in self.qualified if self.team else [None]:
            for day in (today() + timedelta(days=n) for n in range(7)):
                midnight = datetime.combine(day, time.min, SALON_TZ)
                for start, end in self._windows(member, day):
                    first_start = midnight - (midnight - start) // SLOT_STEP * SLOT_STEP  # the next quarter hour
                    if first_start + self.length <= end:
                        return True
        return False

    def _clashes(self, staff_id: uuid.UUID | None, start: datetime, end: datetime) -> int:
        days = {start.astimezone(SALON_TZ).date(), end.astimezone(SALON_TZ).date()}
        visits = {visit for day in days for visit in self._booked[staff_id, day]} if len(days) > 1 else self._booked[staff_id, days.pop()]
        return sum(a < end and b > start for a, b in visits)

    def _is_off(self, staff_id: uuid.UUID | None, start: datetime, end: datetime) -> bool:
        day = start.astimezone(SALON_TZ).date()
        for off in self._time_off:
            if off.staff_id not in (None, staff_id) or off.first_day > day or (off.last_day and off.last_day < day):
                continue
            if off.start_time is None:
                return True
            off_start, off_end = _window(day, off)
            if off_start < end and off_end > start:
                return True
        return False

    def _is_free(self, member: Staff, start: datetime, end: datetime) -> bool:
        windows = self._windows(member, start.astimezone(SALON_TZ).date())
        return (
            any(a <= start and end <= b for a, b in windows)
            and not self._clashes(member.id, start, end)
            and not self._is_off(member.id, start, end)
        )

    def free_staff(self, start: datetime) -> list[Staff]:
        """Who could take this appointment."""
        end = start + self.length
        free = [member for member in self.team if self._is_free(member, start, end)]
        if len(free) <= self._clashes(None, start, end):
            return []  # everyone who is free is needed for bookings that name nobody
        return [member for member in free if member in self.qualified]

    def _room_without_team(self, start: datetime) -> bool:
        end = start + self.length
        windows = self._windows(None, start.astimezone(SALON_TZ).date())
        return (
            any(a <= start and end <= b for a, b in windows)
            and not self._clashes(None, start, end)
            and not self._is_off(None, start, end)
        )

    def is_possible(self, start: datetime, staff_id: uuid.UUID | None) -> bool:
        if not self.team:
            return staff_id is None and self._room_without_team(start)
        free = self.free_staff(start)
        return bool(free) if staff_id is None else any(member.id == staff_id for member in free)

    def assign(self, start: datetime, staff_id: uuid.UUID | None) -> uuid.UUID | None:
        """The stylist for this appointment, or SlotUnavailable.

        For "anyone", picks the free person with the least booked that day.
        None is only returned for a salon that has no team.
        """
        if not self.takes_bookings:
            raise SlotUnavailable("This salon isn't taking online bookings yet. Please contact them directly.")
        if not self.is_possible(start, staff_id):
            raise SlotUnavailable("That time isn't available. Please choose another one.")
        if staff_id is not None or not self.team:
            return staff_id
        return min(self.free_staff(start), key=lambda member: len(self._booked[member.id, start.astimezone(SALON_TZ).date()])).id

    def times(self, day: date, staff_id: uuid.UUID | None, after: datetime, until: datetime) -> Iterator[datetime]:
        """Start times on this day, on the quarter hour, later than `after` and no later than `until`."""
        start = datetime.combine(day, time.min, SALON_TZ)
        members = [None] if not self.team else [m for m in self.qualified if staff_id in (None, m.id)]
        windows = [window for member in members for window in self._windows(member, day)]
        while start.date() == day:
            if after < start <= until and any(a <= start and start + self.length <= b for a, b in windows):
                if self.is_possible(start, staff_id):
                    yield start
            start += SLOT_STEP


def _last_bookable_day() -> date:
    return today() + timedelta(days=BOOKING_HORIZON_DAYS)


def bookable_days(from_date: date | None, days: int) -> tuple[date, date]:
    """The asked-for days, cut to those that can be booked. Empty (last before first) if none can."""
    first = max(from_date or today(), today())
    last_bookable = _last_bookable_day()
    return first, min(min(first, last_bookable) + timedelta(days=days - 1), last_bookable)


def has_free_time(schedule: Schedule, services: list[Service], day: date) -> bool:
    """Whether a client could book any of these services on this day."""
    now = datetime.now(timezone.utc)
    latest = now + timedelta(days=BOOKING_HORIZON_DAYS)
    for service in sorted(services, key=lambda s: s.duration_minutes):  # short ones are likelier to fit
        schedule.choose(service)
        if schedule.takes_bookings and any(True for _ in schedule.times(day, None, now, latest)):
            return True
    return False


def free_times(
    schedule: Schedule,
    first: date,
    last: date,
    staff_id: uuid.UUID | None,
    leave_out: datetime | None = None,
    grace: timedelta = timedelta(),
) -> AvailabilityResponse:
    now = datetime.now(timezone.utc)
    latest = now + timedelta(days=BOOKING_HORIZON_DAYS)
    calendar = [first + timedelta(days=n) for n in range((last - first).days + 1)]
    return AvailabilityResponse(
        takes_bookings=schedule.takes_bookings,
        last_date=_last_bookable_day(),
        days=[
            DayAvailability(date=day, times=[t for t in schedule.times(day, staff_id, now - grace, latest) if t != leave_out])
            for day in calendar
        ],
    )
