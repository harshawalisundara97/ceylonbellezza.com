import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import booking_limits, client_records, booking_emails, localtime, offers
from app.booking_choice import check_visit
from app.booking_link import token_for
from app.booking_rules import (
    InvalidTime,
    SlotUnavailable,
    client_limits,
    ensure_allowed_time,
    lock_salon,
    place,
    set_first_status,
)
from app.database import get_db
from app.models import Booking, ContentBlock, GalleryItem, Salon, SalonHours, Service, Staff
from app.ratings import ratings, rounded
from app.rate_limit import BOOKING, client_address, enforce
from app.schemas.public import (
    PublicGalleryItemRead,
    PublicSalonDetail,
    PublicSalonSummary,
    PublicServiceRead,
    PublicStaffRead,
)
from app.schemas.booking import (
    AvailabilityResponse, BookingCreated, BookingCreateRequest, BookingRead, ChosenService, ClientServiceRead, FreeTimesRequest,
)
from app.schemas.booking_rules import BookingRules
from app.schemas.hours import DayHours
from app.schedule import Schedule, bookable_days, free_times

router = APIRouter(prefix="/salons", tags=["public"])


def salon_summaries(db: Session, *where) -> list[PublicSalonSummary]:
    """Active salons, by name."""
    price_subquery = (
        db.query(Service.salon_id, func.min(Service.price).label("starting_price"))
        .filter(~Service.archived)
        .group_by(Service.salon_id)
        .subquery()
    )
    rows = (
        db.query(Salon, price_subquery.c.starting_price)
        .outerjoin(price_subquery, Salon.id == price_subquery.c.salon_id)
        .filter(Salon.status == "active", *where)
        .order_by(Salon.name, Salon.id)
        .all()
    )
    return [
        PublicSalonSummary(
            **PublicSalonSummary.model_validate(salon).model_dump(exclude={"starting_price"}),
            starting_price=float(starting_price) if starting_price is not None else None,
        )
        for salon, starting_price in rows
    ]


@router.get("", response_model=list[PublicSalonSummary])
def list_active_salons(db: Session = Depends(get_db)):
    return salon_summaries(db)


@router.get("/{slug}", response_model=PublicSalonDetail)
def get_salon_by_slug(slug: str, db: Session = Depends(get_db)):
    salon = _active_salon(slug, db)

    services = db.query(Service).filter(Service.salon_id == salon.id, ~Service.archived).all()
    staff = db.query(Staff).filter(Staff.salon_id == salon.id, ~Staff.archived).all()
    gallery = (
        db.query(GalleryItem).filter(GalleryItem.salon_id == salon.id).all() if salon.has_module("gallery") else []
    )
    content_blocks = db.query(ContentBlock).filter(ContentBlock.salon_id == salon.id).all()

    by_salon = ratings(db)
    rated = db.query(by_salon).filter(by_salon.c.salon_id == salon.id).first()
    hours = db.query(SalonHours).filter(SalonHours.salon_id == salon.id).order_by(SalonHours.day_of_week).all()

    promotions, packages = offers.public(db, salon.id)

    return PublicSalonDetail(
        id=salon.id,
        slug=salon.slug,
        name=salon.name,
        category=salon.category,
        city=salon.city,
        address=salon.address,
        phone=salon.phone if salon.has_module("contact_form") else "",
        latitude=salon.latitude,
        longitude=salon.longitude,
        template_settings=salon.template_settings,
        rating=rounded(rated.rating) if rated else None,
        review_count=rated.review_count if rated else 0,
        services=[PublicServiceRead.model_validate(s) for s in services],
        staff=[PublicStaffRead.model_validate(s) for s in staff],
        gallery=[PublicGalleryItemRead.model_validate(g) for g in gallery],
        opening_hours=[DayHours.model_validate(h) for h in hours],
        takes_online_bookings=salon.has_module("booking"),
        booking_rules=BookingRules.of(salon),
        content={
            block.key: block.value
            for block in content_blocks
            if block.key != "contact_info" or salon.has_module("contact_form")
        },
        promotions=promotions,
        packages=packages,
    )


def _active_salon(slug: str, db: Session) -> Salon:
    salon = db.query(Salon).filter(Salon.slug == slug, Salon.status == "active").first()
    if salon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salon not found")
    return salon


def _bookable_salon(slug: str, db: Session) -> Salon:
    salon = _active_salon(slug, db)
    if not salon.has_module("booking"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This salon doesn't take online bookings. Please contact them directly.",
        )
    return salon


@router.get("/{slug}/availability", response_model=AvailabilityResponse)
def list_free_times(
    slug: str,
    service_id: uuid.UUID,
    staff_id: uuid.UUID | None = None,
    from_date: date | None = None,
    days: int = Query(default=14, ge=1, le=31),
    db: Session = Depends(get_db),
):
    """For one service. Kept for older versions of the site."""
    choice = ChosenService(service_id=service_id, staff_id=staff_id)
    return list_free_times_for_visit(slug, FreeTimesRequest(services=[choice], from_date=from_date, days=days), db)


@router.post("/{slug}/availability", response_model=AvailabilityResponse)
def list_free_times_for_visit(slug: str, payload: FreeTimesRequest, db: Session = Depends(get_db)):
    """When all of these services fit after each other. Changes nothing."""
    salon = _bookable_salon(slug, db)
    parts = check_visit(salon, [(choice.service_id, choice.staff_id) for choice in payload.services], db)
    first, last = bookable_days(payload.from_date, payload.days, client_limits(salon))
    return free_times(Schedule(db, salon, parts, first, last), first, last, client_limits(salon))


@router.post("/{slug}/bookings", response_model=BookingCreated, status_code=status.HTTP_201_CREATED)
def create_booking(slug: str, payload: BookingCreateRequest, request: Request, db: Session = Depends(get_db)):
    enforce(
        db, BOOKING, client_address(request), message="Too many booking requests. Please wait a while or call the salon."
    )
    salon = _bookable_salon(slug, db)
    parts = check_visit(salon, payload.chosen(), db)

    try:
        ensure_allowed_time(payload.scheduled_at, client_limits(salon))
    except InvalidTime as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    booking_limits.hold(db, payload.customer_phone, payload.customer_email)
    lock_salon(db, salon.id)
    booking_limits.ensure_room(db, salon, payload.customer_phone, payload.customer_email)
    day = payload.scheduled_at.astimezone(localtime.SALON_TZ).date()
    try:
        parts = Schedule(db, salon, parts, day, day).assign(payload.scheduled_at)
    except SlotUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    booking = Booking(
        salon_id=salon.id,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_email=payload.customer_email,
        gender=payload.gender.value,
    )
    place(booking, payload.scheduled_at, parts)
    set_first_status(booking, salon)
    client_records.attach(db, booking)
    db.add(booking)
    db.flush()
    email_sent = booking_emails.booking_received(db, booking)
    db.commit()
    db.refresh(booking)
    created = BookingCreated(
        **BookingRead.model_validate(booking).model_dump(),
        services=[ClientServiceRead.model_validate(part) for part in booking.services],
        manage_token=token_for(booking.id),
    )
    created.email_sent = email_sent
    return created
