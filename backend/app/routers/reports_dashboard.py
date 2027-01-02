import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Response
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app import localtime, reports
from app.auth.dependencies import get_current_salon_admin
from app.client_records import attach_missing
from app.csv_file import csv_file
from app.database import get_db
from app.models import Booking, Payment, Sale
from app.models.booking import with_services
from app.period import Period, period
from app.schemas.booking import DashboardBookingRead
from app.schemas.report import DayCount, MemberLoad, Overview, Report

router = APIRouter(prefix="/dashboard", tags=["reports"])


@router.get("/reports", response_model=Report)
def read_report(days: Period = Depends(period), admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    attach_missing(db, salon_id)
    taken, refunded = reports.money(db, salon_id, days)
    came, new = reports.clients(db, salon_id, days)
    return Report(
        walk_ins=reports.walk_ins(db, salon_id, days)[0],
        statuses=reports.statuses(db, salon_id, days), value=reports.value(db, salon_id, days), taken=taken, refunded=refunded,
        clients=came, new_clients=new, services=reports.by_service(db, salon_id, days), staff=reports.by_staff(db, salon_id, days),
        days=reports.by_day(db, salon_id, days),
    )


@router.get("/reports/bookings.csv")
def export_bookings(days: Period = Depends(period), admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """For the salon's accounts, a line for each service. What was paid for the whole visit is on its first line, so sums are right.

    Clients are left out: a booking is named by its reference."""
    signed = case((Payment.kind == "refund", -Payment.amount), else_=Payment.amount)
    paid = (
        db.query(Sale.booking_id, func.sum(signed).label("paid")).join(Payment, Payment.sale_id == Sale.id)
        .filter(Sale.salon_id == uuid.UUID(admin["salon_id"])).group_by(Sale.booking_id).subquery()
    )
    rows = (
        db.query(Booking, paid.c.paid)
        .options(*with_services())
        .outerjoin(paid, paid.c.booking_id == Booking.id)
        .filter(Booking.salon_id == uuid.UUID(admin["salon_id"]), days.includes(Booking.scheduled_at))
        .order_by(Booking.scheduled_at, Booking.reference)
    )
    header = ["Reference", "Day", "Time", "Service", "Stylist", "Status", "Price", "Paid"]
    lines = []
    for booking, amount in rows:
        for part in booking.services:
            when = part.starts_at.astimezone(localtime.SALON_TZ)
            paid_here = amount if part is booking.services[0] else None
            lines.append([
                booking.reference, f"{when:%Y-%m-%d}", f"{when:%H:%M}", part.service_name, part.staff_name, booking.status, part.price, paid_here,
            ])
    name = f"bookings-{days.first}-to-{days.last}.csv"
    return Response(
        csv_file(header, lines), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


def _bookings(query) -> list[DashboardBookingRead]:
    return [DashboardBookingRead.model_validate(booking) for booking in query]


@router.get("/overview", response_model=Overview)
def read_overview(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    attach_missing(db, salon_id)
    today = localtime.today()
    span = lambda first, last: period(today + timedelta(days=first), today + timedelta(days=last))
    listed = (
        db.query(Booking).options(*with_services())
        .filter(Booking.salon_id == salon_id).order_by(Booking.scheduled_at)
    )
    pending = listed.filter(Booking.status == "pending", Booking.scheduled_at >= span(0, 0).start)
    coming, month = reports.statuses(db, salon_id, span(1, 7)), span(-29, 0)
    loads: dict[uuid.UUID, dict[str, int]] = {}
    for row in reports.by_staff(db, salon_id, span(0, 6)):
        loads.setdefault(row.id, {})["week"] = row.booked
    for row in reports.by_staff(db, salon_id, month):
        loads.setdefault(row.id, {})["completed_30"] = row.completed
    loads.pop(None, None)
    seen = db.query(func.count(Booking.client_record_id.distinct())).filter(
        Booking.salon_id == salon_id, month.includes(Booking.scheduled_at)
    )
    return Overview(
        has_bookings=db.query(Booking.id).filter(Booking.salon_id == salon_id).first() is not None,
        today=_bookings(listed.filter(span(0, 0).includes(Booking.scheduled_at), Booking.status != "cancelled")),
        coming=coming["pending"] + coming["confirmed"], coming_pending=coming["pending"],
        pending=_bookings(pending.limit(8)), pending_count=pending.count(),
        statuses_30=reports.statuses(db, salon_id, month), value_30=reports.value(db, salon_id, month), clients_30=seen.scalar(),
        days=[DayCount(day=row.day, booked=row.booked) for row in reports.by_day(db, salon_id, span(-14, 7))],
        services_90=reports.by_service(db, salon_id, span(-89, 0)),
        team=[MemberLoad(staff_id=member, week=load.get("week", 0), completed_30=load.get("completed_30", 0)) for member, load in loads.items()],
    )
