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


def _totals(db: Session, days: Period) -> MarketplaceTotals:
    booked, completed, no_shows, value, salons = (
        db.query(
            reports.BOOKED, reports.COMPLETED, reports.NO_SHOWS, reports.VALUE,
            func.count(func.distinct(Booking.salon_id)).filter(Booking.status != "cancelled"),
        ).filter(days.includes(Booking.scheduled_at)).one()
    )
    new_salons = db.query(func.count(Salon.id)).filter(days.includes(Salon.created_at)).scalar()
    return MarketplaceTotals(
        booked=booked, completed=completed, no_shows=no_shows, value=value, salons_with_bookings=salons, new_salons=new_salons
    )


@router.get("", response_model=MarketplaceReport)
def read_marketplace(days: Period = Depends(period), db: Session = Depends(get_db)):
    first = days.first - timedelta(days=(days.last - days.first).days + 1)
    before = Period(first, days.first - timedelta(days=1), localtime.day_start(first), days.start)
    listed = dict(db.query(Salon.status, func.count()).group_by(Salon.status).all())
    salons = (
        db.query(Salon.id, Salon.name, Salon.city, Salon.status, reports.BOOKED, reports.COMPLETED, reports.NO_SHOWS, reports.VALUE)
        .outerjoin(Booking, (Booking.salon_id == Salon.id) & days.includes(Booking.scheduled_at))
        .group_by(Salon.id).order_by(reports.BOOKED.desc(), func.lower(Salon.name), Salon.id)
    )
    names = ("id", "name", "city", "status", "booked", "completed", "no_shows", "value")
    return MarketplaceReport(
        active_salons=listed.get("active", 0), suspended_salons=listed.get("suspended", 0),
        now=_totals(db, days), before=_totals(db, before),
        salons=[SalonRow(**dict(zip(names, row))) for row in salons],
    )
