import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin
from app.booking_rules import lock_salon
from app.database import get_db
from app.localtime import SALON_TZ, day_start, today
from app.models import Booking, BookingService, Staff, TimeOff
from app.schemas.time_off import TimeOffCreated, TimeOffCreateRequest, TimeOffRead

router = APIRouter(prefix="/dashboard/time-off", tags=["time off"])


@router.get("", response_model=list[TimeOffRead])
def list_time_off(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """Current and future entries."""
    return (
        db.query(TimeOff)
        .filter(
            TimeOff.salon_id == uuid.UUID(admin["salon_id"]), or_(TimeOff.last_day.is_(None), TimeOff.last_day >= today())
        )
        .order_by(TimeOff.first_day, TimeOff.start_time)
        .all()
    )


def _name(db: Session, staff_id: uuid.UUID | None) -> str:
    return db.get(Staff, staff_id).name if staff_id else "Whole salon"


def _affected(db: Session, off: TimeOff) -> list[str]:
    """References of visits with a service in that time."""
    query = db.query(BookingService, Booking.reference).join(Booking, Booking.id == BookingService.booking_id).filter(
        Booking.salon_id == off.salon_id,
        Booking.status.in_(("pending", "confirmed")),
        BookingService.starts_at >= day_start(max(off.first_day, today())),
    )
    if off.staff_id is not None:
        query = query.filter(BookingService.staff_id == off.staff_id)
    found = []
    for part, reference in query.order_by(BookingService.starts_at):
        start, end = part.starts_at.astimezone(SALON_TZ), part.ends_at.astimezone(SALON_TZ)
        if off.last_day is not None and start.date() > off.last_day:
            break
        if off.start_time is None or (f"{start:%H:%M}" < off.end_time and f"{end:%H:%M}" > off.start_time):
            found.append(reference)
    return list(dict.fromkeys(found))


@router.post("", response_model=TimeOffCreated, status_code=status.HTTP_201_CREATED)
def add_time_off(
    payload: TimeOffCreateRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    salon_id = uuid.UUID(admin["salon_id"])
    if payload.staff_id is not None:
        staff = db.get(Staff, payload.staff_id)
        if staff is None or staff.salon_id != salon_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found")
    lock_salon(db, salon_id)  # so a booking made at this moment is either refused or listed below
    off = TimeOff(salon_id=salon_id, **payload.model_dump())
    db.add(off)
    db.flush()
    audit.record(db, admin, "time_off.added", _name(db, off.staff_id), {"days": ["", f"{off.first_day} to {off.last_day or 'further notice'}"]})
    affected = _affected(db, off)
    db.commit()
    db.refresh(off)
    return TimeOffCreated(**TimeOffRead.model_validate(off).model_dump(), bookings_affected=affected)


@router.delete("/{time_off_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_time_off(time_off_id: uuid.UUID, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    off = db.get(TimeOff, time_off_id)
    if off is None or off.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time off not found")
    audit.record(db, admin, "time_off.removed", _name(db, off.staff_id))
    db.delete(off)
    db.commit()
