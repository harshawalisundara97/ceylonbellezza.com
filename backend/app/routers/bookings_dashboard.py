import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime
from sqlalchemy import func, literal, text
from sqlalchemy.orm import Session

from app import audit, booking_emails, client_records, localtime
from app.auth.dependencies import get_current_salon_admin, get_salon_member, only_own_bookings
from app.booking_choice import check_choice, check_visit
from app.booking_rules import (
    InvalidTime,
    Part,
    SlotUnavailable,
    StatusChangeRefused,
    ensure_allowed_time,
    salon_limits,
    ensure_staff_free,
    ensure_status_change,
    lock_salon,
    parts_of,
    place,
)
from app.database import get_db
from app.models import Booking, Salon, Service, Staff
from app.models.booking import UNSEEN
from app.schedule import Schedule, bookable_days, free_times
from app.schemas.booking import (
    AvailabilityResponse,
    BookingRead,
    BookingStatus,
    BookingStatusUpdateRequest,
    DashboardBookingRead,
    NewBookings,
    SalonBookingCreated,
    SalonBookingCreateRequest,
    SalonBookingMoveRequest,
)

router = APIRouter(prefix="/dashboard/bookings", tags=["bookings"])


@router.get("", response_model=list[DashboardBookingRead])
def list_bookings(
    from_date: date | None = None,
    to_date: date | None = None,
    status: BookingStatus | None = None,
    staff_id: uuid.UUID | None = None,
    newest_first: bool = False,
    limit: int | None = Query(default=None, ge=1, le=500),
    admin: dict = Depends(get_salon_member),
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
    own = only_own_bookings(admin)
    if own is not None:
        query = query.filter(Booking.done_by(own))
    if to_date is not None:
        # to_date is inclusive of the whole calendar day, so the exclusive
        # upper bound is midnight of the day *after* to_date.
        end = localtime.day_start(to_date) + timedelta(days=1)
        query = query.filter(Booking.scheduled_at < end)
    if status is not None:
        query = query.filter(Booking.status == status)

    if staff_id is not None:
        query = query.filter(Booking.done_by(staff_id))

    rows = query.order_by(Booking.scheduled_at.desc() if newest_first else Booking.scheduled_at.asc()).limit(limit)

    return [
        DashboardBookingRead(
            **BookingRead.model_validate(booking).model_dump(),
            service_name=service_name,
            staff_name=staff_name,
            client_record_id=booking.client_record_id,
        )
        for booking, service_name, staff_name in rows
    ]


def _get_owned_booking(booking_id: uuid.UUID, admin: dict, db: Session) -> Booking:
    booking = db.get(Booking, booking_id)
    own = only_own_bookings(admin)
    if booking is None or booking.salon_id != uuid.UUID(admin["salon_id"]) or (own and own not in [s.staff_id for s in booking.services]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    return booking


def _is_recent(booking: Booking) -> bool:
    """So tidying up old bookings doesn't ask people about visits they have forgotten."""
    return datetime.now(timezone.utc) - booking.ends_at < timedelta(days=7)


def _read(db: Session, booking: Booking) -> dict:
    staff = db.get(Staff, booking.staff_id) if booking.staff_id else None
    return {
        **BookingRead.model_validate(booking).model_dump(),
        "service_name": db.get(Service, booking.service_id).name,
        "staff_name": staff.name if staff else None,
        "client_record_id": booking.client_record_id,
    }


def _schedule_to_move(
    db: Session, salon: Salon, booking: Booking, service: Service, staff_id: uuid.UUID | None, first: date, last: date
) -> Schedule:
    """As first agreed, as if this booking were not in the way. The chosen stylist is for the first service."""
    schedule = Schedule(db, salon, parts_of(booking), first, last, ignore_booking_id=booking.id)
    schedule.keep_stylists()
    schedule.choose([replace(schedule.parts[0], service_id=service.id, staff_id=staff_id), *schedule.parts[1:]])
    return schedule


def _assign(schedule: Schedule, starts_at: datetime) -> list[Part]:
    if not schedule.takes_bookings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Add your opening hours on the Team page before making bookings."
        )
    try:
        return schedule.assign(starts_at)
    except SlotUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


def _check_time(starts_at: datetime, salon: Salon) -> date:
    """The appointment's day in Sri Lanka."""
    try:
        ensure_allowed_time(starts_at, salon_limits(salon))
    except InvalidTime as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return starts_at.astimezone(localtime.SALON_TZ).date()


LONG_AGO = datetime(2000, 1, 1, tzinfo=timezone.utc)


@router.get("/new", response_model=NewBookings)
def count_new_bookings(
    since: AwareDatetime | None = None, admin: dict = Depends(get_salon_member), db: Session = Depends(get_db)
):
    """Every open console asks this twice a minute, so it is one query."""
    waiting, arrived, latest = (
        db.query(
            func.count().filter(Booking.status == "pending"),
            func.count().filter(Booking.requested_at > since) if since else literal(0),
            func.max(Booking.requested_at),
        )
        .filter(
            Booking.salon_id == uuid.UUID(admin["salon_id"]),
            Booking.scheduled_at > datetime.now(timezone.utc),
            text(UNSEEN),
            *([Booking.done_by(own)] if (own := only_own_bookings(admin)) else []),
        )
        .one()
    )
    return NewBookings(waiting=waiting, arrived=arrived, latest=max(latest or LONG_AGO, since or LONG_AGO))


@router.get("/availability", response_model=AvailabilityResponse)
def list_free_times(
    service_id: uuid.UUID,
    staff_id: uuid.UUID | None = None,
    booking_id: uuid.UUID | None = None,
    from_date: date | None = None,
    days: int = Query(default=14, ge=1, le=31),
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    """Give `booking_id` when moving that booking: it keeps its length and is not in its own way."""
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    booking = _get_owned_booking(booking_id, admin, db) if booking_id else None
    service = check_choice(
        salon, service_id, staff_id, db, allow_archived_service=booking is not None and booking.service_id == service_id
    )
    first, last = bookable_days(from_date, days, salon_limits(salon))
    if booking:
        schedule = _schedule_to_move(db, salon, booking, service, staff_id, first, last)
    else:
        schedule = Schedule(db, salon, [Part.of(service, staff_id)], first, last)
    return free_times(schedule, first, last, salon_limits(salon))


@router.post("", response_model=SalonBookingCreated, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: SalonBookingCreateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    parts = check_visit(salon, [(payload.service_id, payload.staff_id)], db)
    day = _check_time(payload.scheduled_at, salon)

    lock_salon(db, salon.id)
    parts = _assign(Schedule(db, salon, parts, day, day), payload.scheduled_at)
    booking = Booking(
        salon_id=salon.id,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_email=payload.customer_email,
        gender=payload.gender.value,
        status="confirmed",  # the salon made it, so there is nothing left to agree
    )
    place(booking, payload.scheduled_at, parts)
    client_records.attach(db, booking)
    db.add(booking)
    db.flush()
    audit.record(db, admin, "booking.created", booking.reference)
    ahead = booking.scheduled_at > datetime.now(timezone.utc)
    email_sent = ahead and booking_emails.booking_made_by_salon(db, booking)
    db.commit()
    db.refresh(booking)
    return SalonBookingCreated(**_read(db, booking), email_sent=email_sent)


@router.post("/{booking_id}/move", response_model=SalonBookingCreated)
def move_booking(
    booking_id: uuid.UUID,
    payload: SalonBookingMoveRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    booking = _get_owned_booking(booking_id, admin, db)
    salon = db.get(Salon, booking.salon_id)
    service = check_choice(salon, booking.service_id, payload.staff_id, db, allow_archived_service=True)
    day = _check_time(payload.scheduled_at, salon)

    lock_salon(db, salon.id)
    db.refresh(booking)
    if booking.status not in ("pending", "confirmed"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only pending or confirmed bookings can be moved.")
    schedule = _schedule_to_move(db, salon, booking, service, payload.staff_id, day, day)
    previous_start, previous = booking.scheduled_at, parts_of(booking)
    parts = _assign(schedule, payload.scheduled_at)
    if payload.scheduled_at == previous_start and parts == previous:
        return _read(db, booking)

    place(booking, payload.scheduled_at, parts)
    booking.status = "confirmed"  # the salon chose this time
    names = {member.id: member.name for member in schedule.team}
    changes = {}
    if booking.scheduled_at != previous_start:
        changes["time"] = [f"{t.astimezone(localtime.SALON_TZ):%Y-%m-%d %H:%M}" for t in (previous_start, booking.scheduled_at)]
    if parts != previous:
        changes["stylist"] = [", ".join(names.get(part.staff_id, "") for part in found) for found in (previous, parts)]
    audit.record(db, admin, "booking.moved", booking.reference, changes)
    ahead = booking.scheduled_at > datetime.now(timezone.utc)
    email_sent = ahead and booking_emails.booking_changed_by_salon(db, booking, previous_start)
    db.commit()
    db.refresh(booking)
    return SalonBookingCreated(**_read(db, booking), email_sent=email_sent)


@router.patch("/{booking_id}", response_model=BookingRead)
def update_booking_status(
    booking_id: uuid.UUID,
    payload: BookingStatusUpdateRequest,
    admin: dict = Depends(get_salon_member),
    db: Session = Depends(get_db),
):
    booking = _get_owned_booking(booking_id, admin, db)
    # Refresh inside the lock: another request may have changed it since it was loaded.
    lock_salon(db, booking.salon_id)
    db.refresh(booking)
    _get_owned_booking(booking_id, admin, db)  # it may just have been moved to a colleague
    previous = booking.status
    if payload.status != previous:
        try:
            ensure_status_change(previous, payload.status, booking.scheduled_at)
        except StatusChangeRefused as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if payload.status != "cancelled" and previous == "cancelled":
        try:
            ensure_staff_free(db, booking)
        except SlotUnavailable as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    booking.status = payload.status
    if booking.status != previous:
        booking.confirmed_automatically = False  # the salon has dealt with it
        audit.record(db, admin, "booking.status", booking.reference, {"status": [previous, booking.status]})

    # Only a real change is news, and only while the appointment is still ahead.
    if booking.status != previous and booking.scheduled_at > datetime.now(timezone.utc):
        if booking.status == "confirmed":
            booking_emails.booking_confirmed(db, booking)
        elif booking.status == "cancelled":
            booking_emails.booking_cancelled_by_salon(db, booking)
    if booking.status == "completed" and previous in ("pending", "confirmed") and _is_recent(booking):
        booking_emails.visit_completed(db, booking)
    db.commit()
    db.refresh(booking)
    return booking
