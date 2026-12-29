"""Salon ratings, worked out from the reviews that are not hidden."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Review


def ratings(db: Session):
    """A subquery with salon_id, rating and review_count. Salons without reviews are not in it."""
    return (
        db.query(Review.salon_id, func.avg(Review.rating).label("rating"), func.count(Review.id).label("review_count"))
        .filter(~Review.hidden)
        .group_by(Review.salon_id)
        .subquery()
    )


def rounded(rating) -> float | None:
    return round(float(rating), 1) if rating is not None else None
