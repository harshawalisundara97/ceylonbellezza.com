import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit, booking_emails, localtime
from app.auth.dependencies import get_current_salon_admin
from app.booking_rules import SlotUnavailable, ensure_staff_free, lock_salon
from app.database import get_db
from app.models import Booking, Service, Staff
from app.schemas.booking import BookingRead, BookingStatus, BookingStatusUpdateRequest, DashboardBookingRead

router = APIRouter(prefix="/dashboard/bookings", tags=["bookings"])


@router.get("", response_model=list[DashboardBookingRead])
def list_bookings(
    from_date: date | None = None,
    to_date: date | None = None,
    status: BookingStatus | None = None,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    start = localtime.day_start(from_date or localtime.today())

    query = (
        db.query(Booking, Service.name, Staff.name)
        .join(Service, Booking.service_id == Service.id)
        .outerjoin(Staff, Booking.staff_id == Staff.id)
        .filter(
            Booking.salon_id == uuid.UUID(admin["salon_id"]),
            Booking.scheduled_at >= start,
        )
    )
    if to_date is not None:
        # to_date is inclusive of the whole calendar day, so the exclusive
        # upper bound is midnight of the day *after* to_date.
        end = localtime.day_start(to_date) + timedelta(days=1)
        query = query.filter(Booking.scheduled_at < end)
    if status is not None:
        query = query.filter(Booking.status == status)

    rows = query.order_by(Booking.scheduled_at.asc()).all()

    return [
        DashboardBookingRead(
            **BookingRead.model_validate(booking).model_dump(),
            service_name=service_name,
            staff_name=staff_name,
        )
        for booking, service_name, staff_name in rows
    ]


def _get_owned_booking(booking_id: uuid.UUID, admin: dict, db: Session) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None or booking.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    return booking


@router.patch("/{booking_id}", response_model=BookingRead)
def update_booking_status(
    booking_id: uuid.UUID,
    payload: BookingStatusUpdateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    booking = _get_owned_booking(booking_id, admin, db)
    # Refresh inside the lock: another request may have changed it since it was loaded.
    lock_salon(db, booking.salon_id)
    db.refresh(booking)
    previous = booking.status
    if payload.status != "cancelled" and previous == "cancelled" and booking.staff_id is not None:
        try:
            ensure_staff_free(db, booking.staff_id, booking.scheduled_at, booking.ends_at, booking.id)
        except SlotUnavailable as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    booking.status = payload.status
    if booking.status != previous:
        audit.record(db, admin, "booking.status", booking.reference, {"status": [previous, booking.status]})
    db.commit()
    db.refresh(booking)

    # Only a real change is news, and only while the appointment is still ahead.
    if booking.status != previous and booking.scheduled_at > datetime.now(timezone.utc):
        if booking.status == "confirmed":
            booking_emails.booking_confirmed(db, booking)
        elif booking.status == "cancelled":
            booking_emails.booking_cancelled_by_salon(db, booking)
    return booking
