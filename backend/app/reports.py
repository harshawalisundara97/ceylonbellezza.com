"""Totals over a salon's bookings. Days are days in Sri Lanka."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Date, case, cast, func
from sqlalchemy.orm import Session

from app.models import Booking, Payment, Service, Staff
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


def _in(salon_id: uuid.UUID, days: Period):
    return (Booking.salon_id == salon_id) & days.includes(Booking.scheduled_at)


def statuses(db: Session, salon_id: uuid.UUID, days: Period) -> dict[str, int]:
    found = dict(db.query(Booking.status, func.count()).filter(_in(salon_id, days)).group_by(Booking.status).all())
    return {name: found.get(name, 0) for name in STATUSES}


def value(db: Session, salon_id: uuid.UUID, days: Period) -> Decimal:
    return db.query(VALUE).filter(_in(salon_id, days)).scalar()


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


def _rows(query) -> list[ReportRow]:
    return [
        ReportRow(id=row_id, name=name or "Any stylist", booked=booked, completed=completed, no_shows=no_shows, value=amount)
        for row_id, name, booked, completed, no_shows, amount in query
    ]


def by_service(db: Session, salon_id: uuid.UUID, days: Period) -> list[ReportRow]:
    query = db.query(Service.id, Service.name, BOOKED, COMPLETED, NO_SHOWS, VALUE).join(Booking, Booking.service_id == Service.id)
    return _rows(query.filter(_in(salon_id, days)).group_by(Service.id).order_by(BOOKED.desc(), Service.name))


def by_staff(db: Session, salon_id: uuid.UUID, days: Period) -> list[ReportRow]:
    query = db.query(Staff.id, Staff.name, BOOKED, COMPLETED, NO_SHOWS, VALUE).select_from(Booking).outerjoin(Staff, Staff.id == Booking.staff_id)
    return _rows(query.filter(_in(salon_id, days)).group_by(Staff.id).order_by(BOOKED.desc(), Staff.name))


def by_day(db: Session, salon_id: uuid.UUID, days: Period) -> list[ReportDay]:
    """Every day of the period, also those without bookings."""
    query = db.query(LOCAL_DAY, BOOKED, VALUE).filter(_in(salon_id, days)).group_by(LOCAL_DAY)
    found: dict[date, tuple] = {day: (booked, amount) for day, booked, amount in query}
    every = (days.first + timedelta(days=n) for n in range((days.last - days.first).days + 1))
    return [ReportDay(day=day, booked=found.get(day, (0, 0))[0], value=found.get(day, (0, 0))[1]) for day in every]
