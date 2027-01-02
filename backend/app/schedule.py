"""Works out when a salon can take an appointment.

`Schedule` is the only place that knows the answer. The free-time lookup and
the booking route both ask it, so a time offered to a client is one the
booking route accepts.

The rules, all in Sri Lankan time:
- A visit has one or more services, straight after each other. All of them fit,
  or the visit does not.
- Each service fits inside the salon's opening hours.
- Its stylist performs it, is working all that time and has nothing else on.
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
from dataclasses import replace
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.booking_rules import Part, SlotUnavailable, TimeLimits
from app.localtime import SALON_TZ, day_start, today
from app.models import Booking, BookingService, Salon, SalonHours, Service, Staff, StaffAvailability, TimeOff
from app.schemas.booking import AvailabilityResponse, DayAvailability

SLOT_STEP = timedelta(minutes=15)
LONGEST_SERVICE = timedelta(days=1)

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

        busy = BookingService
        bookings = db.query(busy.salon_id, busy.staff_id, busy.starts_at, busy.ends_at).join(Booking, Booking.id == busy.booking_id).filter(
            busy.salon_id.in_(salon_ids),
            Booking.status != "cancelled",
            busy.starts_at < day_start(last_day + timedelta(days=1)),
            # No service is this long. It lets the index skip years of past bookings.
            busy.starts_at > day_start(first_day) - LONGEST_SERVICE,
            busy.ends_at > day_start(first_day),
        )
        if ignore_booking_id is not None:
            bookings = bookings.filter(Booking.id != ignore_booking_id)
        self.booked: dict[uuid.UUID, list[tuple]] = defaultdict(list)
        for salon_id, *visit in bookings:
            self.booked[salon_id].append(visit)


class Schedule:
    """Everything needed to answer for a visit to a salon between two days."""

    def __init__(
        self,
        db: Session,
        salon: Salon,
        parts: list[Part],
        first_day: date,
        last_day: date,
        ignore_booking_id: uuid.UUID | None = None,
        calendars: Calendars | None = None,
    ):
        found = calendars or Calendars(db, [salon.id], first_day, last_day, ignore_booking_id)
        self.team = found.team[salon.id]
        self.choose(parts)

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

    def choose(self, parts: list[Part]) -> None:
        """Answer for these services of the salon from now on, without loading anything again."""
        self.parts = parts
        self._qualified = [[member for member in self.team if part.service_id in member.service_ids] for part in parts]

    @property
    def has_someone(self) -> bool:
        """Whether the team can do every service."""
        return all(self._qualified)

    def keep_stylists(self) -> None:
        """Anyone may take over from a stylist who has stopped doing a service."""
        self.choose([
            part if any(member.id == part.staff_id for member in qualified) else replace(part, staff_id=None)
            for part, qualified in zip(self.parts, self._qualified)
        ])

    @property
    def takes_bookings(self) -> bool:
        return bool(self._opening) or all(any(m.id in self._working for m in qualified) for qualified in self._qualified)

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
        """Whether each service fits the usual hours of a week, whatever is booked or off."""
        return all(self._fits_a_week(part, qualified) for part, qualified in zip(self.parts, self._qualified))

    def _fits_a_week(self, part: Part, qualified: list[Staff]) -> bool:
        for member in qualified if self.team else [None]:
            for day in (today() + timedelta(days=n) for n in range(7)):
                midnight = datetime.combine(day, time.min, SALON_TZ)
                for start, end in self._windows(member, day):
                    first_start = midnight - (midnight - start) // SLOT_STEP * SLOT_STEP  # the next quarter hour
                    if first_start + part.length <= end:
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

    def _free_for(self, part: Part, qualified: list[Staff], start: datetime) -> list[Staff]:
        """Who could do this service then. Services of one visit are never in each other's way."""
        end = start + part.length
        free = [member for member in self.team if self._is_free(member, start, end)]
        if len(free) <= self._clashes(None, start, end):
            return []  # everyone who is free is needed for bookings that name nobody
        return [member for member in free if member in qualified and part.staff_id in (None, member.id)]

    def _room_without_team(self, start: datetime, end: datetime) -> bool:
        windows = self._windows(None, start.astimezone(SALON_TZ).date())
        return (
            any(a <= start and end <= b for a, b in windows)
            and not self._clashes(None, start, end)
            and not self._is_off(None, start, end)
        )

    def _starts(self, start: datetime) -> Iterator[datetime]:
        """When each service begins."""
        for part in self.parts:
            yield start
            start += part.length

    def is_possible(self, start: datetime) -> bool:
        steps = zip(self.parts, self._qualified, self._starts(start))
        if not self.team:
            return all(part.staff_id is None and self._room_without_team(begins, begins + part.length) for part, _, begins in steps)
        return all(self._free_for(part, qualified, begins) for part, qualified, begins in steps)

    def assign(self, start: datetime) -> list[Part]:
        """The services with their stylists, or SlotUnavailable.

        For "anyone", picks the free person who can do most of the visit, so the client changes chairs less, and then
        the one with the least booked that day. A stylist is only missing for a salon that has no team.
        """
        if not self.takes_bookings:
            raise SlotUnavailable("This salon isn't taking online bookings yet. Please contact them directly.")
        if not self.is_possible(start):
            raise SlotUnavailable("That time isn't available. Please choose another one.")
        if not self.team:
            return self.parts
        day = start.astimezone(SALON_TZ).date()
        free = [self._free_for(*step) for step in zip(self.parts, self._qualified, self._starts(start))]
        preference = lambda member: (-sum(member in others for others in free), len(self._booked[member.id, day]))
        return [replace(part, staff_id=min(members, key=preference).id) for part, members in zip(self.parts, free)]

    def times(self, day: date, limits: TimeLimits) -> Iterator[datetime]:
        """Start times on this day, on the quarter hour, within the limits."""
        now = datetime.now(timezone.utc)
        start = datetime.combine(day, time.min, SALON_TZ)
        first = self.parts[0]
        members = [None] if not self.team else [m for m in self._qualified[0] if first.staff_id in (None, m.id)]
        windows = [window for member in members for window in self._windows(member, day)]
        while start.date() == day:
            if limits.allow(start, now) and any(a <= start and start + first.length <= b for a, b in windows):
                if self.is_possible(start):
                    yield start
            start += SLOT_STEP


def bookable_days(from_date: date | None, days: int, limits: TimeLimits) -> tuple[date, date]:
    """The asked-for days, cut to those that can be booked. Empty (last before first) if none can."""
    first = max(from_date or today(), today())
    return first, min(min(first, limits.last_day) + timedelta(days=days - 1), limits.last_day)


def has_free_time(schedule: Schedule, services: list[Service], day: date, limits: TimeLimits) -> bool:
    """Whether a client could book any of these services on this day."""
    for service in sorted(services, key=lambda s: s.duration_minutes):  # short ones are likelier to fit
        schedule.choose([Part.of(service)])
        if schedule.takes_bookings and any(True for _ in schedule.times(day, limits)):
            return True
    return False


def free_times(
    schedule: Schedule,
    first: date,
    last: date,
    limits: TimeLimits,
    leave_out: datetime | None = None,
) -> AvailabilityResponse:
    calendar = [first + timedelta(days=n) for n in range((last - first).days + 1)]
    return AvailabilityResponse(
        takes_bookings=schedule.takes_bookings,
        last_date=limits.last_day,
        days=[DayAvailability(date=day, times=[t for t in schedule.times(day, limits) if t != leave_out]) for day in calendar],
    )
