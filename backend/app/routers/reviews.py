"""Reviews: read by everyone, hidden by operators. Clients write them from their booking link (client_booking.py)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_platform_admin
from app.database import get_db
from app.models import Booking, Review, Salon, Service
from app.schemas.review import PublicReviewPage, PublicReviewRead, ReviewForOperator, ReviewVisibilityRequest

public_router = APIRouter(prefix="/salons", tags=["public"])
operator_router = APIRouter(prefix="/admin/reviews", tags=["reviews"], dependencies=[Depends(get_current_platform_admin)])


def _public(review: Review, service_name: str) -> dict:
    return dict(
        id=review.id, author=review.author, rating=review.rating, comment=review.comment,
        service_name=service_name, created_at=review.created_at,
    )


@public_router.get("/{slug}/reviews", response_model=PublicReviewPage)
def list_reviews(
    slug: str,
    skip: int = Query(default=0, ge=0, le=100_000),
    limit: int = Query(default=5, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Newest first."""
    query = (
        db.query(Review, Service.name)
        .join(Booking, Booking.id == Review.booking_id)
        .join(Service, Service.id == Booking.service_id)
        .join(Salon, Salon.id == Review.salon_id)
        .filter(Salon.slug == slug, Salon.status == "active", ~Review.hidden)
    )
    rows = query.order_by(Review.created_at.desc(), Review.id).offset(skip).limit(limit)
    return PublicReviewPage(reviews=[PublicReviewRead(**_public(*row)) for row in rows], total=query.count())


def _for_operator(review: Review, service_name: str, salon: Salon, reference: str) -> ReviewForOperator:
    return ReviewForOperator(
        **_public(review, service_name), salon_name=salon.name, salon_slug=salon.slug, booking_reference=reference, hidden=review.hidden
    )


def _all(db: Session):
    return (
        db.query(Review, Service.name, Salon, Booking.reference)
        .join(Booking, Booking.id == Review.booking_id)
        .join(Service, Service.id == Booking.service_id)
        .join(Salon, Salon.id == Review.salon_id)
    )


@operator_router.get("", response_model=list[ReviewForOperator])
def list_all_reviews(
    skip: int = Query(default=0, ge=0, le=1_000_000), limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)
):
    return [_for_operator(*row) for row in _all(db).order_by(Review.created_at.desc(), Review.id).offset(skip).limit(limit)]


@operator_router.patch("/{review_id}", response_model=ReviewForOperator)
def set_visibility(
    review_id: uuid.UUID,
    payload: ReviewVisibilityRequest,
    admin: dict = Depends(get_current_platform_admin),
    db: Session = Depends(get_db),
):
    row = _all(db).filter(Review.id == review_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    review, _, salon, reference = row
    if review.hidden != payload.hidden:
        review.hidden = payload.hidden
        audit.record(db, admin, "review.hidden" if review.hidden else "review.shown", reference, salon_id=salon.id)
        db.commit()
    return _for_operator(*row)
