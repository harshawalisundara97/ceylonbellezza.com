import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.auth.dependencies import get_current_salon_admin, get_salon_member
from app.database import get_db
from app.models import BookingService, SaleLine, Service, ServiceOption, Staff, staff_services
from app.schemas.archive import ArchiveRequest
from app.schemas.service import OptionIn, ServiceRead, ServiceUpdateRequest, ServiceWithOptionsRequest

router = APIRouter(prefix="/dashboard/services", tags=["services"])


def _set_options(service: Service, wanted: list[OptionIn]) -> None:
    """Options that are not in the list go. Bookings made with them keep what was agreed."""
    known = {option.id: option for option in service.options}
    kept = []
    for position, new in enumerate(wanted):
        option = known.pop(new.id, None) if new.id else None  # each one once
        if new.id and option is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This service has just been changed. Close it and open it again.")
        option = option or ServiceOption(id=uuid.uuid4(), salon_id=service.salon_id)
        option.position, option.name, option.price, option.duration_minutes = position, new.name, new.price, new.duration_minutes
        kept.append(option)
    service.options = kept


def _use_lowest(service: Service) -> None:
    if service.options:
        service.price = min(option.price for option in service.options)
        service.duration_minutes = min(option.duration_minutes for option in service.options)


def _in_words(service: Service) -> str:
    return ", ".join(f"{o.name} {o.price:.2f} ({o.duration_minutes} min)" for o in service.options)


@router.post("", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceWithOptionsRequest,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    service = Service(salon_id=uuid.UUID(admin["salon_id"]), **payload.model_dump(exclude={"options"}))
    _set_options(service, payload.options)
    _use_lowest(service)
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
    return db.query(Service).options(selectinload(Service.options)).filter(Service.salon_id == uuid.UUID(admin["salon_id"])).all()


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
    before = _in_words(service)
    for field, value in payload.model_dump(exclude={"options"}).items():
        setattr(service, field, value)
    if payload.options is not None:
        _set_options(service, payload.options)
    _use_lowest(service)
    changes = audit.changed_fields(service)
    if _in_words(service) != before:
        changes["options"] = [audit.short(before), audit.short(_in_words(service))]
    audit.record(db, admin, "service.changed", service.name, changes)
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
