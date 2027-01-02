import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin, get_salon_member
from app.database import get_db
from app.models import BookingService, SaleLine, Service, Staff, staff_services
from app.schemas.archive import ArchiveRequest
from app.schemas.service import ServiceCreateRequest, ServiceRead, ServiceUpdateRequest

router = APIRouter(prefix="/dashboard/services", tags=["services"])


@router.post("", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    service = Service(salon_id=uuid.UUID(admin["salon_id"]), **payload.model_dump())
    db.add(service)
    db.flush()
    # Everyone performs a new service until the owner says otherwise on the Team page.
    for staff in db.query(Staff).filter(Staff.salon_id == service.salon_id):
        staff.services.append(service)
    audit.record(db, admin, "service.created", service.name)
    db.commit()
    db.refresh(service)
    return service


@router.get("", response_model=list[ServiceRead])
def list_services(admin: dict = Depends(get_salon_member), db: Session = Depends(get_db)):
    return db.query(Service).filter(Service.salon_id == uuid.UUID(admin["salon_id"])).all()


def _get_owned_service(service_id: uuid.UUID, admin: dict, db: Session) -> Service:
    service = db.get(Service, service_id)
    if service is None or service.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    return service


@router.patch("/{service_id}", response_model=ServiceRead)
def update_service(
    service_id: uuid.UUID,
    payload: ServiceUpdateRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    service = _get_owned_service(service_id, admin, db)
    for field, value in payload.model_dump().items():
        setattr(service, field, value)
    audit.record(db, admin, "service.changed", service.name, audit.changed_fields(service))
    db.commit()
    db.refresh(service)
    return service


@router.put("/{service_id}/archived", response_model=ServiceRead)
def archive_service(
    service_id: uuid.UUID,
    payload: ArchiveRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    """Bookings already made for it stay as they are."""
    service = _get_owned_service(service_id, admin, db)
    if service.archived != payload.archived:
        service.archived = payload.archived
        audit.record(db, admin, "service.archived" if service.archived else "service.restored", service.name)
        db.commit()
        db.refresh(service)
    return service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: uuid.UUID,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    service = _get_owned_service(service_id, admin, db)
    used = (db.query(BookingService.id).filter(BookingService.service_id == service.id), db.query(SaleLine.id).filter(SaleLine.service_id == service.id))
    if any(found.first() is not None for found in used):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This service has bookings or sales and can't be deleted. You can archive it instead.",
        )
    db.execute(staff_services.delete().where(staff_services.c.service_id == service.id))
    db.delete(service)
    audit.record(db, admin, "service.deleted", service.name)
    db.commit()
