import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app import audit, personal_data
from app.auth.dependencies import get_current_salon_admin, get_salon_member, get_salon_owner
from app.database import get_db
from app.models import Salon
from app.onboarding import look_up_position
from app.schemas.salon import SalonProfile, SalonProfileRead

router = APIRouter(prefix="/dashboard/salon", tags=["salon profile"])


def _read(salon: Salon, admin: dict) -> SalonProfileRead:
    return SalonProfileRead(
        slug=salon.slug,
        status=salon.status,
        name=salon.name,
        address=salon.address,
        city=salon.city,
        phone=salon.phone,
        cover_image=(salon.template_settings or {}).get("hero_image") or "",
        your_role=admin["salon_role"],
        your_staff_id=admin["staff_id"],
    )


@router.get("", response_model=SalonProfileRead)
def read_profile(admin: dict = Depends(get_salon_member), db: Session = Depends(get_db)):
    return _read(db.get(Salon, uuid.UUID(admin["salon_id"])), admin)


@router.put("", response_model=SalonProfileRead)
def save_profile(payload: SalonProfile, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    moved = (payload.address, payload.city) != (salon.address, salon.city)
    # The old position would be wrong for a new address, so it goes even if no new one is found.
    position = look_up_position(payload.address, payload.city) if moved else (salon.latitude, salon.longitude)

    salon.name, salon.address, salon.city, salon.phone = payload.name, payload.address, payload.city, payload.phone
    salon.latitude, salon.longitude = position
    changes = {k: v for k, v in audit.changed_fields(salon).items() if k not in ("latitude", "longitude")}
    old_cover = (salon.template_settings or {}).get("hero_image") or ""
    if payload.cover_image != old_cover:
        salon.template_settings = {**(salon.template_settings or {}), "hero_image": payload.cover_image}
        changes["cover_photo"] = [old_cover, payload.cover_image]
    if changes:
        audit.record(db, admin, "salon.profile", salon.name, changes)
    db.commit()
    db.refresh(salon)
    return _read(salon, admin)


@router.get("/export")
def export_everything(admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    file = personal_data.export_salon(db, salon)
    audit.record(db, admin, "salon.exported", salon.name)
    db.commit()
    return Response(file, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{salon.slug}.zip"'})
