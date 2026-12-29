"""How the whole marketplace is doing. Totals only: nothing here says who booked."""

from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import localtime, reports
from app.auth.dependencies import get_current_platform_admin
from app.database import get_db
from app.models import Booking, Salon
from app.period import Period, period
from app.schemas.report import MarketplaceReport, MarketplaceTotals, SalonRow

router = APIRouter(prefix="/admin/reports", tags=["reports"], dependencies=[Depends(get_current_platform_admin)])


def _by_salon(db: Session, days: Period) -> list[SalonRow]:
    """Every salon, also those without bookings, busiest first."""
    rows = (
        db.query(Salon.id, Salon.name, Salon.city, Salon.status, reports.BOOKED, reports.COMPLETED, reports.NO_SHOWS, reports.VALUE)
        .outerjoin(Booking, (Booking.salon_id == Salon.id) & days.includes(Booking.scheduled_at))
        .group_by(Salon.id).order_by(reports.BOOKED.desc(), func.lower(Salon.name), Salon.id)
    )
    names = ("id", "name", "city", "status", "booked", "completed", "no_shows", "value")
    return [SalonRow(**dict(zip(names, row))) for row in rows]


def _totals(db: Session, days: Period, salons: list[SalonRow]) -> MarketplaceTotals:
    return MarketplaceTotals(
        **{name: sum(getattr(salon, name) for salon in salons) for name in ("booked", "completed", "no_shows", "value")},
        salons_with_bookings=sum(salon.booked > 0 for salon in salons),
        new_salons=db.query(func.count(Salon.id)).filter(days.includes(Salon.created_at)).scalar(),
    )


@router.get("", response_model=MarketplaceReport)
def read_marketplace(days: Period = Depends(period), db: Session = Depends(get_db)):
    first = days.first - timedelta(days=(days.last - days.first).days + 1)
    before = Period(first, days.first - timedelta(days=1), localtime.day_start(first), days.start)
    listed = dict(db.query(Salon.status, func.count()).group_by(Salon.status).all())
    salons = _by_salon(db, days)
    return MarketplaceReport(
        active_salons=listed.get("active", 0), suspended_salons=listed.get("suspended", 0),
        now=_totals(db, days, salons), before=_totals(db, before, _by_salon(db, before)), salons=salons,
    )
