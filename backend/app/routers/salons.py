import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit, personal_data
from app.auth.dependencies import get_current_platform_admin
from app.database import get_db
from app.models import Salon
from app.onboarding import add_salon, find_position
from app.schemas.salon import ModuleToggleRequest, SalonCreateRequest, SalonEraseRequest, SalonRead, StatusUpdateRequest

router = APIRouter(prefix="/admin/salons", tags=["salons"], dependencies=[Depends(get_current_platform_admin)])


@router.post("", response_model=SalonRead, status_code=status.HTTP_201_CREATED)
def create_salon(payload: SalonCreateRequest, admin: dict = Depends(get_current_platform_admin), db: Session = Depends(get_db)):
    salon = add_salon(db, payload, find_position(payload), payload.admin_email, payload.admin_password)
    audit.record(db, admin, "salon.created", salon.name, salon_id=salon.id)
    db.commit()
    db.refresh(salon)
    return salon


@router.get("", response_model=list[SalonRead])
def list_salons(db: Session = Depends(get_db)):
    return db.query(Salon).all()


@router.patch("/{salon_id}/modules", response_model=SalonRead)
def toggle_modules(
    salon_id: uuid.UUID,
    payload: ModuleToggleRequest,
    admin: dict = Depends(get_current_platform_admin),
    db: Session = Depends(get_db),
):
    salon = db.get(Salon, salon_id)
    if salon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salon not found")
    before, after = salon.enabled_modules or {}, payload.model_dump()
    salon.enabled_modules = after
    changes = {name: [str(before.get(name, True)), str(on)] for name, on in after.items() if before.get(name, True) != on}
    audit.record(db, admin, "salon.features", salon.name, changes, salon.id)
    db.commit()
    db.refresh(salon)
    return salon


@router.patch("/{salon_id}/status", response_model=SalonRead)
def update_status(
    salon_id: uuid.UUID,
    payload: StatusUpdateRequest,
    admin: dict = Depends(get_current_platform_admin),
    db: Session = Depends(get_db),
):
    salon = db.get(Salon, salon_id)
    if salon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salon not found")
    salon.status = payload.status
    audit.record(db, admin, "salon.status", salon.name, audit.changed_fields(salon), salon.id)
    db.commit()
    db.refresh(salon)
    return salon


@router.post("/{salon_id}/erase", status_code=status.HTTP_204_NO_CONTENT)
def erase_salon(
    salon_id: uuid.UUID,
    payload: SalonEraseRequest,
    admin: dict = Depends(get_current_platform_admin),
    db: Session = Depends(get_db),
):
    """There is no way back, so the salon must be suspended already and its name typed out."""
    salon = db.get(Salon, salon_id)
    if salon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salon not found")
    if salon.status != "suspended":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Suspend the salon first.")
    if payload.name.strip() != salon.name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Type the salon's name exactly as it is shown.")
    audit.record(db, admin, "salon.erased", salon.name, salon_id=salon.id)
    try:
        personal_data.erase_salon(db, salon)
    except personal_data.UpcomingBookings:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Clients still have upcoming bookings here. They must be over or cancelled first."
        )
    db.commit()
