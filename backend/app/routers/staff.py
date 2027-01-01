import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin, get_salon_member
from app.booking_rules import lock_salon
from app.database import get_db
from app.models import Booking, SaleLine, Service, Staff, StaffAvailability
from app.schemas.archive import ArchiveRequest
from app.schemas.staff import StaffCreateRequest, StaffRead, StaffUpdateRequest
from app.schemas.staff_availability import AvailabilityCreateRequest, AvailabilityRead, AvailabilityUpdateRequest

router = APIRouter(prefix="/dashboard/staff", tags=["staff"])


def _salon_services(service_ids: list[uuid.UUID] | None, salon_id: uuid.UUID, db: Session) -> list[Service]:
    """The salon's services with these ids, or all of them for None."""
    query = db.query(Service).filter(Service.salon_id == salon_id)
    if service_ids is None:
        return query.all()
    services = query.filter(Service.id.in_(service_ids)).all()
    if len(services) != len(set(service_ids)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose services from your own salon"
        )
    return services


@router.post("", response_model=StaffRead, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    salon_id = uuid.UUID(admin["salon_id"])
    staff = Staff(salon_id=salon_id, **payload.model_dump(exclude={"service_ids"}))
    staff.services = _salon_services(payload.service_ids, salon_id, db)
    db.add(staff)
    audit.record(db, admin, "staff.created", staff.name)
    db.commit()
    db.refresh(staff)
    return staff


@router.get("", response_model=list[StaffRead])
def list_staff(admin: dict = Depends(get_salon_member), db: Session = Depends(get_db)):
    return db.query(Staff).filter(Staff.salon_id == uuid.UUID(admin["salon_id"])).all()


def _get_owned_staff(staff_id: uuid.UUID, admin: dict, db: Session) -> Staff:
    staff = db.get(Staff, staff_id)
    if staff is None or staff.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found")
    return staff


@router.patch("/{staff_id}", response_model=StaffRead)
def update_staff(
    staff_id: uuid.UUID,
    payload: StaffUpdateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    staff = _get_owned_staff(staff_id, admin, db)
    for field, value in payload.model_dump(exclude={"service_ids"}).items():
        setattr(staff, field, value)
    changes = audit.changed_fields(staff)
    if payload.service_ids is not None and set(payload.service_ids) != set(staff.service_ids):
        before = sorted(service.name for service in staff.services)
        staff.services = _salon_services(payload.service_ids, staff.salon_id, db)
        changes["services"] = [", ".join(before), ", ".join(sorted(service.name for service in staff.services))]
    audit.record(db, admin, "staff.changed", staff.name, changes)
    db.commit()
    db.refresh(staff)
    return staff


@router.put("/{staff_id}/archived", response_model=StaffRead)
def archive_staff(
    staff_id: uuid.UUID,
    payload: ArchiveRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    staff = _get_owned_staff(staff_id, admin, db)
    lock_salon(db, staff.salon_id)  # so nobody books them in the meantime
    db.refresh(staff)
    if staff.archived == payload.archived:
        return staff
    if payload.archived:
        upcoming = db.query(Booking.id).filter(
            Booking.staff_id == staff.id, Booking.status.in_(("pending", "confirmed")), Booking.ends_at > datetime.now(timezone.utc)
        ).count()
        if upcoming:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{staff.name} still has upcoming bookings ({upcoming}). Move or cancel them first.",
            )
    staff.archived = payload.archived
    audit.record(db, admin, "staff.archived" if staff.archived else "staff.restored", staff.name)
    db.commit()
    db.refresh(staff)
    return staff


@router.delete("/{staff_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_staff(
    staff_id: uuid.UUID,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    staff = _get_owned_staff(staff_id, admin, db)
    used = (db.query(Booking.id).filter(Booking.staff_id == staff.id), db.query(SaleLine.id).filter(SaleLine.staff_id == staff.id))
    if any(found.first() is not None for found in used):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This staff member has bookings or sales and can't be deleted. You can archive them instead.",
        )
    db.query(StaffAvailability).filter(StaffAvailability.staff_id == staff.id).delete()
    audit.record(db, admin, "staff.deleted", staff.name)
    db.delete(staff)  # also removes its links to services
    db.commit()


def _get_owned_availability(availability_id: uuid.UUID, staff_id: uuid.UUID, db: Session) -> StaffAvailability:
    availability = db.get(StaffAvailability, availability_id)
    if availability is None or availability.staff_id != staff_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Availability entry not found")
    return availability


@router.get("/{staff_id}/availability", response_model=list[AvailabilityRead])
def list_availability(
    staff_id: uuid.UUID,
    admin: dict = Depends(get_salon_member),
    db: Session = Depends(get_db),
):
    _get_owned_staff(staff_id, admin, db)
    return db.query(StaffAvailability).filter(StaffAvailability.staff_id == staff_id).all()


@router.post("/{staff_id}/availability", response_model=AvailabilityRead, status_code=status.HTTP_201_CREATED)
def create_availability(
    staff_id: uuid.UUID,
    payload: AvailabilityCreateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    staff = _get_owned_staff(staff_id, admin, db)
    audit.record(db, admin, "staff.hours_changed", staff.name)
    availability = StaffAvailability(staff_id=staff_id, **payload.model_dump())
    db.add(availability)
    db.commit()
    db.refresh(availability)
    return availability


@router.put("/{staff_id}/availability/{availability_id}", response_model=AvailabilityRead)
def update_availability(
    staff_id: uuid.UUID,
    availability_id: uuid.UUID,
    payload: AvailabilityUpdateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    staff = _get_owned_staff(staff_id, admin, db)
    availability = _get_owned_availability(availability_id, staff_id, db)
    audit.record(db, admin, "staff.hours_changed", staff.name)
    for field, value in payload.model_dump().items():
        setattr(availability, field, value)
    db.commit()
    db.refresh(availability)
    return availability


@router.delete("/{staff_id}/availability/{availability_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_availability(
    staff_id: uuid.UUID,
    availability_id: uuid.UUID,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    staff = _get_owned_staff(staff_id, admin, db)
    availability = _get_owned_availability(availability_id, staff_id, db)
    audit.record(db, admin, "staff.hours_changed", staff.name)
    db.delete(availability)
    db.commit()
