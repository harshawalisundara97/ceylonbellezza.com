"""Totals over a salon's visits: bookings, and services sold to people who walked in. Days are days in Sri Lanka.

A walk-in counts as one completed visit, however many services it had, at the prices before any discount, as bookings do.
One that was refunded in full was no visit."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Date, case, cast, func
from sqlalchemy.orm import Session

from app.models import Booking, BookingService, Payment, Sale, SaleLine, Service, Staff
from app.period import Period
from app.schemas.report import ReportDay, ReportRow

STATUSES = ("pending", "confirmed", "completed", "no_show", "cancelled")
LOCAL_DAY = cast(func.timezone("Asia/Colombo", Booking.scheduled_at), Date)


def count_if(condition):
    return func.count(case((condition, 1)))


BOOKED = count_if(Booking.status != "cancelled")  # a missing booking has no status, so it does not count
COMPLETED = count_if(Booking.status == "completed")
NO_SHOWS = count_if(Booking.status == "no_show")
VALUE = func.coalesce(func.sum(case((Booking.status == "completed", Booking.price))), 0)
EARNED = func.coalesce(func.sum(case((Booking.status == "completed", BookingService.price))), 0)  # of one service or stylist


def _in(salon_id: uuid.UUID, days: Period):
    return (Booking.salon_id == salon_id) & days.includes(Booking.scheduled_at)


def _walked_in(db: Session, salon_id: uuid.UUID, days: Period, *columns):
    """The services of walk-ins. Extras and products are left out, as they are for bookings."""
    return (
        db.query(*columns).select_from(SaleLine).join(Sale, Sale.id == SaleLine.sale_id)
        .filter(
            Sale.salon_id == salon_id, days.includes(Sale.created_at), ~Sale.cancelled, SaleLine.service_id.is_not(None),
        )
    )


VISITS = func.count(SaleLine.sale_id.distinct())
SOLD = func.coalesce(func.sum(SaleLine.amount), 0)


def walk_ins(db: Session, salon_id: uuid.UUID, days: Period) -> tuple[int, Decimal]:
    """How many, and their value."""
    return _walked_in(db, salon_id, days, VISITS, SOLD).one()


def statuses(db: Session, salon_id: uuid.UUID, days: Period) -> dict[str, int]:
    found = dict(db.query(Booking.status, func.count()).filter(_in(salon_id, days)).group_by(Booking.status).all())
    found["completed"] = found.get("completed", 0) + walk_ins(db, salon_id, days)[0]
    return {name: found.get(name, 0) for name in STATUSES}


def value(db: Session, salon_id: uuid.UUID, days: Period) -> Decimal:
    return db.query(VALUE).filter(_in(salon_id, days)).scalar() + walk_ins(db, salon_id, days)[1]


def money(db: Session, salon_id: uuid.UUID, days: Period) -> tuple[Decimal, Decimal]:
    """Taken and refunded."""
    query = db.query(Payment.kind, func.sum(Payment.amount)).filter(Payment.salon_id == salon_id, days.includes(Payment.created_at))
    found = dict(query.group_by(Payment.kind).all())
    return found.get("payment", Decimal(0)), found.get("refund", Decimal(0))


def clients(db: Session, salon_id: uuid.UUID, days: Period) -> tuple[int, int]:
    """Who came, and how many of them for the first time. Bookings need their client: see attach_missing."""
    first_visits = (
        db.query(func.min(Booking.scheduled_at).label("first"), func.max(case((days.includes(Booking.scheduled_at), 1))).label("came"))
        .filter(Booking.salon_id == salon_id, Booking.status == "completed", Booking.scheduled_at < days.end)
        .group_by(Booking.client_record_id).subquery()
    )
    return db.query(count_if(first_visits.c.came == 1), count_if(days.includes(first_visits.c.first))).one()


def _rows(query, walked_in) -> list[ReportRow]:
    rows = {row_id: list(row) for row_id, *row in query}
    for row_id, name, visits, amount in walked_in:
        row = rows.setdefault(row_id, [name, 0, 0, 0, 0])
        row[1], row[2], row[4] = row[1] + visits, row[2] + visits, row[4] + amount
    ordered = sorted(rows.items(), key=lambda item: (-item[1][1], item[1][0] is None, (item[1][0] or "").casefold()))
    return [
        ReportRow(id=row_id, name=name or "Any stylist", booked=booked, completed=completed, no_shows=no_shows, value=amount)
        for row_id, (name, booked, completed, no_shows, amount) in ordered
    ]


def by_service(db: Session, salon_id: uuid.UUID, days: Period) -> list[ReportRow]:
    query = (
        db.query(Service.id, Service.name, BOOKED, COMPLETED, NO_SHOWS, EARNED)
        .join(BookingService, BookingService.service_id == Service.id).join(Booking, Booking.id == BookingService.booking_id)
    )
    walked_in = (
        _walked_in(db, salon_id, days, Service.id, Service.name, func.count(), SOLD)
        .join(Service, Service.id == SaleLine.service_id).group_by(Service.id)
    )
    return _rows(query.filter(_in(salon_id, days)).group_by(Service.id), walked_in)


def by_staff(db: Session, salon_id: uuid.UUID, days: Period) -> list[ReportRow]:
    """A visit counts once for each stylist who did part of it, with the value of that part."""
    visits = [func.count(case((Booking.status.in_(those), Booking.id)).distinct()) for those in (STATUSES[:4], ["completed"], ["no_show"])]
    query = (
        db.query(Staff.id, Staff.name, *visits, EARNED).select_from(Booking)
        .join(BookingService, BookingService.booking_id == Booking.id).outerjoin(Staff, Staff.id == BookingService.staff_id)
    )
    walked_in = _walked_in(db, salon_id, days, Staff.id, Staff.name, VISITS, SOLD).outerjoin(Staff, Staff.id == SaleLine.staff_id).group_by(Staff.id)
    return _rows(query.filter(_in(salon_id, days)).group_by(Staff.id), walked_in)


def by_day(db: Session, salon_id: uuid.UUID, days: Period) -> list[ReportDay]:
    """Every day of the period, also those without bookings."""
    query = db.query(LOCAL_DAY, BOOKED, VALUE).filter(_in(salon_id, days)).group_by(LOCAL_DAY)
    found: dict[date, tuple] = {day: (booked, amount) for day, booked, amount in query}
    sold_on = cast(func.timezone("Asia/Colombo", Sale.created_at), Date)
    for day, visits, amount in _walked_in(db, salon_id, days, sold_on, VISITS, SOLD).group_by(sold_on):
        booked, before = found.get(day, (0, 0))
        found[day] = (booked + visits, before + amount)
    every = (days.first + timedelta(days=n) for n in range((days.last - days.first).days + 1))
    return [ReportDay(day=day, booked=found.get(day, (0, 0))[0], value=found.get(day, (0, 0))[1]) for day in every]
