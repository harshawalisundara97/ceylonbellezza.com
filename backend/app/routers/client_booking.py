"""What a client can do with the private link to their booking."""

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import booking_emails, localtime
from app.booking_link import booking_id_from
from app.booking_rules import InvalidTime, SlotUnavailable, change_until, client_limits, ensure_allowed_time, lock_salon, set_first_status
from app.database import get_db
from app.models import Booking, Review, Salon, Service, Staff
from app.rate_limit import BOOKING, client_address, enforce
from app.schedule import Schedule, bookable_days, free_times
from app.schemas.review import OwnReviewRead, ReviewCreateRequest
from app.schemas.booking import AvailabilityResponse, ClientBookingRead, RescheduleRequest

router = APIRouter(prefix="/booking", tags=["client booking"])


def get_booking(x_booking_token: str = Header(default="", max_length=200), db: Session = Depends(get_db)) -> Booking:
    # In a header, not the address, so it stays out of access logs.
    booking_id = booking_id_from(x_booking_token)
    booking = db.get(Booking, booking_id) if booking_id else None
    if booking is None or not booking.customer_phone:  # erased
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="This booking link isn't valid. Please check the whole link was copied."
        )
    return booking


def _can_cancel(booking: Booking, salon: Salon) -> bool:
    return booking.status in ("pending", "confirmed") and change_until(booking, salon) > datetime.now(timezone.utc)


def _can_move(booking: Booking, salon: Salon) -> bool:
    return _can_cancel(booking, salon) and salon.status == "active" and salon.has_module("booking")


def _read(db: Session, booking: Booking) -> ClientBookingRead:
    salon = db.get(Salon, booking.salon_id)
    staff = db.get(Staff, booking.staff_id) if booking.staff_id else None
    review = db.query(Review).filter(Review.booking_id == booking.id).first()
    return ClientBookingRead(
        reference=booking.reference,
        status=booking.status,
        salon_name=salon.name,
        salon_slug=salon.slug if salon.status == "active" else None,
        salon_address=f"{salon.address}, {salon.city}",
        service_name=db.get(Service, booking.service_id).name,
        staff_name=staff.name if staff else None,
        scheduled_at=booking.scheduled_at,
        duration_minutes=booking.duration_minutes,
        price=booking.price,
        upcoming=booking.status in ("pending", "confirmed") and booking.scheduled_at > datetime.now(timezone.utc),
        confirms_automatically=salon.confirms_automatically,
        change_until=change_until(booking, salon),
        can_cancel=_can_cancel(booking, salon),
        can_move=_can_move(booking, salon),
        can_review=review is None and booking.status == "completed",
        review=OwnReviewRead.model_validate(review) if review else None,
    )


def _lock_for_change(db: Session, booking: Booking) -> Salon:
    # Refresh inside the lock: the salon may have changed it since it was loaded.
    lock_salon(db, booking.salon_id)
    db.refresh(booking)
    return db.get(Salon, booking.salon_id)


def _schedule(db: Session, booking: Booking, salon: Salon, first: date, last: date) -> Schedule:
    """The usual rules, for the length first agreed, as if this booking were not in the way."""
    return Schedule(
        db, salon, db.get(Service, booking.service_id), first, last,
        ignore_booking_id=booking.id, length=booking.ends_at - booking.scheduled_at,
    )


def _same_stylist(schedule: Schedule, booking: Booking):
    """Keep the stylist, unless they have stopped doing this service."""
    return booking.staff_id if any(member.id == booking.staff_id for member in schedule.qualified) else None


@router.get("", response_model=ClientBookingRead)
def read_booking(booking: Booking = Depends(get_booking), db: Session = Depends(get_db)):
    return _read(db, booking)


@router.post("/cancel", response_model=ClientBookingRead)
def cancel_booking(booking: Booking = Depends(get_booking), db: Session = Depends(get_db)):
    salon = _lock_for_change(db, booking)
    if booking.status == "cancelled":
        return _read(db, booking)  # pressed twice, or the salon was first
    if not _can_cancel(booking, salon):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This appointment can't be cancelled any more. Please call the salon."
        )
    booking.status = "cancelled"
    booking_emails.booking_cancelled_by_client(db, booking)
    db.commit()
    db.refresh(booking)
    return _read(db, booking)


CANNOT_MOVE = "This appointment can't be moved online. Please call the salon."


@router.get("/availability", response_model=AvailabilityResponse)
def list_new_times(
    from_date: date | None = None,
    days: int = Query(default=14, ge=1, le=31),
    booking: Booking = Depends(get_booking),
    db: Session = Depends(get_db),
):
    salon = db.get(Salon, booking.salon_id)
    if not _can_move(booking, salon):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CANNOT_MOVE)
    first, last = bookable_days(from_date, days, client_limits(salon))
    schedule = _schedule(db, booking, salon, first, last)
    return free_times(schedule, first, last, _same_stylist(schedule, booking), client_limits(salon), leave_out=booking.scheduled_at)


@router.post("/reschedule", response_model=ClientBookingRead)
def move_booking(
    payload: RescheduleRequest, request: Request, booking: Booking = Depends(get_booking), db: Session = Depends(get_db)
):
    enforce(db, BOOKING, client_address(request), message="Too many changes. Please wait a while or call the salon.")
    try:
        ensure_allowed_time(payload.scheduled_at, client_limits(db.get(Salon, booking.salon_id)))
    except InvalidTime as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    salon = _lock_for_change(db, booking)
    if not _can_move(booking, salon):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CANNOT_MOVE)
    if payload.scheduled_at == booking.scheduled_at:
        return _read(db, booking)

    day = payload.scheduled_at.astimezone(localtime.SALON_TZ).date()
    schedule = _schedule(db, booking, salon, day, day)
    try:
        staff_id = schedule.assign(payload.scheduled_at, _same_stylist(schedule, booking))
    except SlotUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    previous_start = booking.scheduled_at
    booking.staff_id = staff_id
    booking.scheduled_at = payload.scheduled_at
    booking.ends_at = payload.scheduled_at + schedule.length
    set_first_status(booking, salon)  # the salon agreed to the old time, not this one
    booking_emails.booking_moved_by_client(db, booking, previous_start)
    db.commit()
    db.refresh(booking)
    return _read(db, booking)


@router.post("/review", response_model=ClientBookingRead, status_code=status.HTTP_201_CREATED)
def write_review(payload: ReviewCreateRequest, booking: Booking = Depends(get_booking), db: Session = Depends(get_db)):
    """Once, after the salon has marked the visit as completed. It stays if the salon changes that later."""
    if booking.status != "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You can review a visit once it is completed.")
    author = (booking.customer_name.split() or ["Client"])[0][:50]
    db.add(Review(booking_id=booking.id, salon_id=booking.salon_id, author=author, **payload.model_dump()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have already reviewed this visit.")
    return _read(db, booking)
