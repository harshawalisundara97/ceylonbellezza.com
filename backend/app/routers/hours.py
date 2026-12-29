import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin, get_salon_member
from app.booking_rules import lock_salon
from app.database import get_db
from app.models import SalonHours
from app.schemas.hours import DayHours, WeekHoursRequest

router = APIRouter(prefix="/dashboard/hours", tags=["hours"])


def _week(db: Session, salon_id: uuid.UUID) -> list[SalonHours]:
    return db.query(SalonHours).filter(SalonHours.salon_id == salon_id).order_by(SalonHours.day_of_week).all()


@router.get("", response_model=list[DayHours])
def list_hours(admin: dict = Depends(get_salon_member), db: Session = Depends(get_db)):
    return _week(db, uuid.UUID(admin["salon_id"]))


@router.put("", response_model=list[DayHours])
def replace_hours(
    payload: WeekHoursRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)  # two saves at once must not mix their days
    db.query(SalonHours).filter(SalonHours.salon_id == salon_id).delete()
    db.add_all(SalonHours(salon_id=salon_id, **day.model_dump()) for day in payload.days)
    audit.record(db, admin, "hours.changed")
    db.commit()
    return _week(db, salon_id)
