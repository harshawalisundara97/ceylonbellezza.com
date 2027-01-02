import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime
from sqlalchemy import func, literal, text
from sqlalchemy.exc import IntegrityError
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
from app.models import Booking, Sale, Salon, Service, Staff
from app.models.booking import UNSEEN, with_services
from app.schedule import Schedule, bookable_days, free_times
from app.schemas.booking import (
    AvailabilityResponse,
    BookingRead,
    BookingStatus,
    BookingStatusUpdateRequest,
    DashboardBookingRead,
    KeptOrNewService,
    NewBookings,
    SalonBookingCreated,
    SalonBookingCreateRequest,
    SalonBookingMoveRequest,
    SalonFreeTimesRequest,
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
        db.query(Booking)
        .options(*with_services())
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

    return query.order_by(Booking.scheduled_at.desc() if newest_first else Booking.scheduled_at.asc()).limit(limit).all()


def _get_owned_booking(booking_id: uuid.UUID, admin: dict, db: Session) -> Booking:
    booking = db.get(Booking, booking_id)
    own = only_own_bookings(admin)
    if booking is None or booking.salon_id != uuid.UUID(admin["salon_id"]) or (own and own not in [s.staff_id for s in booking.services]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    return booking


def _is_recent(booking: Booking) -> bool:
    """So tidying up old bookings doesn't ask people about visits they have forgotten."""
    return datetime.now(timezone.utc) - booking.ends_at < timedelta(days=7)


def _read(booking: Booking, **more) -> SalonBookingCreated:
    return SalonBookingCreated(**DashboardBookingRead.model_validate(booking).model_dump(), **more)


def _schedule_to_move(
    db: Session, salon: Salon, booking: Booking, service: Service, staff_id: uuid.UUID | None, first: date, last: date
) -> Schedule:
    """As first agreed, as if this booking were not in the way. The chosen stylist is for the first service."""
    schedule = Schedule(db, salon, parts_of(booking), first, last, ignore_booking_id=booking.id)
    schedule.keep_stylists()
    schedule.choose([replace(schedule.parts[0], service_id=service.id, staff_id=staff_id), *schedule.parts[1:]])
    return schedule


def _parts(db: Session, salon: Salon, chosen: list[KeptOrNewService], booking: Booking | None, started: bool = False) -> list[Part]:
    """What the salon chose for a visit. Services it already has keep what was agreed, also when no longer offered."""
    rows = {row.id: row for row in booking.services} if booking else {}
    parts = []
    for choice in chosen:
        if choice.id is None:
            parts.append(Part.of(check_choice(salon, choice.service_id, choice.staff_id, db), choice.staff_id))
            continue
        row = rows.pop(choice.id, None)  # each one once
        if row is None or row.service_id != choice.service_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This booking has just been changed. Close it and open it again.")
        if not (started and choice.staff_id == row.staff_id):  # who did it may have left since
            check_choice(salon, choice.service_id, choice.staff_id, db, allow_archived_service=True)
        parts.append(Part(row.service_id, row.ends_at - row.starts_at, row.price, choice.staff_id))
    return parts


def _ensure_unpaid(db: Session, booking: Booking) -> None:
    receipt = db.query(Sale.number).filter(Sale.booking_id == booking.id, ~Sale.cancelled).scalar()
    if receipt is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This booking is already paid. To change its services, refund receipt {receipt} first and take the payment again.",
        )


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


@router.post("/availability", response_model=AvailabilityResponse)
def list_free_times_for_visit(
    payload: SalonFreeTimesRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """When all of these services fit after each other. Changes nothing."""
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    booking = _get_owned_booking(payload.booking_id, admin, db) if payload.booking_id else None
    parts = _parts(db, salon, payload.services, booking)
    first, last = bookable_days(payload.from_date, payload.days, salon_limits(salon))
    return free_times(Schedule(db, salon, parts, first, last, ignore_booking_id=payload.booking_id), first, last, salon_limits(salon))


@router.post("", response_model=SalonBookingCreated, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: SalonBookingCreateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    parts = check_visit(salon, payload.chosen(), db)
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
    return _read(booking, email_sent=email_sent)


@router.post("/{booking_id}/move", response_model=SalonBookingCreated)
def move_booking(
    booking_id: uuid.UUID,
    payload: SalonBookingMoveRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    """Another time, other stylists or other services.

    Until the visit starts, all of it has to fit. After that, its services are a record of what was done, so they are
    never refused, and its time can only stay the same.
    """
    booking = _get_owned_booking(booking_id, admin, db)
    salon = db.get(Salon, booking.salon_id)
    lock_salon(db, salon.id)
    db.refresh(booking)
    now = datetime.now(timezone.utc)
    record_only = payload.services is not None and booking.scheduled_at <= now and payload.scheduled_at == booking.scheduled_at
    if booking.status not in (("pending", "confirmed", "completed") if record_only else ("pending", "confirmed")):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only pending or confirmed bookings can be moved.")
    previous_start, previous, previous_names = booking.scheduled_at, parts_of(booking), booking.service_name
    starts_at = payload.scheduled_at
    if record_only:
        parts = _parts(db, salon, payload.services, booking, started=True)
        # When its first services are taken away, the rest stays at its time. If that is still ahead, the visit has
        # started all the same.
        kept = next((row.starts_at for row in booking.services if row.id == payload.services[0].id), starts_at)
        starts_at = kept if kept <= now else starts_at
    else:
        day = _check_time(starts_at, salon)
        if payload.services is None:
            service = check_choice(salon, booking.service_id, payload.staff_id, db, allow_archived_service=True)
            schedule = _schedule_to_move(db, salon, booking, service, payload.staff_id, day, day)
        else:
            parts = _parts(db, salon, payload.services, booking)
            schedule = Schedule(db, salon, parts, day, day, ignore_booking_id=booking.id)
        parts = _assign(schedule, starts_at)
    if starts_at == previous_start and parts == previous:
        return _read(booking)
    other_services = [(part.service_id, part.price) for part in parts] != [(part.service_id, part.price) for part in previous]
    if other_services:
        _ensure_unpaid(db, booking)

    place(booking, starts_at, parts)
    if booking.status == "pending":
        booking.status = "confirmed"  # the salon chose this
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This stylist has another booking that starts at the same time.")
    names = dict(db.query(Staff.id, Staff.name).filter(Staff.salon_id == salon.id).all())
    changes = {}
    if booking.scheduled_at != previous_start:
        changes["time"] = [f"{t.astimezone(localtime.SALON_TZ):%Y-%m-%d %H:%M}" for t in (previous_start, booking.scheduled_at)]
    if other_services:
        changes["services"] = [previous_names, booking.service_name]
    if [part.staff_id for part in parts] != [part.staff_id for part in previous]:
        changes["stylist"] = [", ".join(names.get(part.staff_id, "") for part in found) for found in (previous, parts)]
    audit.record(db, admin, "booking.moved", booking.reference, changes)
    overlaps = False
    if record_only:
        try:
            ensure_staff_free(db, booking)
        except SlotUnavailable:
            overlaps = True
    ahead = booking.scheduled_at > now
    email_sent = ahead and booking_emails.booking_changed_by_salon(db, booking, previous_start, other_services)
    db.commit()
    db.refresh(booking)
    return _read(booking, email_sent=email_sent, overlaps=overlaps)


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
