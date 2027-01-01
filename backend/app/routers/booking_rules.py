import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin
from app.database import get_db
from app.models import Salon
from app.schemas.booking_rules import BookingRules

router = APIRouter(prefix="/dashboard/booking-rules", tags=["booking rules"])


@router.get("", response_model=BookingRules)
def read_rules(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    return BookingRules.of(db.get(Salon, uuid.UUID(admin["salon_id"])))


@router.put("", response_model=BookingRules)
def save_rules(payload: BookingRules, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """For bookings made from now on, and for changes to the ones already made."""
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    salon.booking_notice_hours = payload.notice_hours
    salon.booking_days_ahead = payload.days_ahead
    salon.change_notice_hours = payload.change_notice_hours
    salon.confirms_automatically = payload.confirms_automatically
    changes = audit.changed_fields(salon)
    if changes:
        audit.record(db, admin, "booking_rules.changed", salon.name, changes)
    db.commit()
    return BookingRules.of(salon)
