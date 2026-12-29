"""Adding a salon together with its owner's sign-in."""

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.geocoding import geocode_address
from app.auth.security import hash_password
from app.models import Salon, SalonAdmin
from app.schemas.salon import SalonDetails


def look_up_position(address: str, city: str) -> tuple[float | None, float | None]:
    try:
        return geocode_address(address, city) or (None, None)
    except Exception:  # e.g. no Google Maps key
        return None, None


def find_position(details: SalonDetails) -> tuple[float | None, float | None]:
    """The position given, or one looked up from the address. Never blocks adding the salon."""
    if details.latitude is not None and details.longitude is not None:
        return details.latitude, details.longitude
    return look_up_position(details.address, details.city)


def add_salon(
    db: Session, details: SalonDetails, position: tuple[float | None, float | None], owner_email: str, password: str
) -> Salon:
    """Adds both without committing, so the caller can save them with its own changes in one step."""
    salon = Salon(
        slug=details.slug,
        name=details.name,
        category=details.category,
        address=details.address,
        city=details.city,
        latitude=position[0],
        longitude=position[1],
    )
    try:
        db.add(salon)
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A salon with this page address already exists")
    try:
        # Whoever adds the salon knows this password, so the owner has to replace it.
        db.add(
            SalonAdmin(
                salon_id=salon.id,
                email=owner_email.strip().lower(),
                password_hash=hash_password(password),
                must_change_password=True,
            )
        )
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An owner with this email already exists")
    return salon
