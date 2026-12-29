"""Promotions and packages of a salon. Owners and managers only."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit, offers
from app.auth.dependencies import get_current_salon_admin
from app.database import get_db
from app.models import Package, Promotion, Service
from app.schemas.archive import ArchiveRequest
from app.schemas.offer import PackageRead, PackageRequest, PromotionRead, PromotionRequest

router = APIRouter(prefix="/dashboard", tags=["offers"])


def _own(model, row_id: uuid.UUID, admin: dict, db: Session):
    row = db.get(model, row_id)
    if row is None or row.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{model.__name__} not found")
    return row


def _check_service(service_id: uuid.UUID, admin: dict, db: Session) -> None:
    if _own(Service, service_id, admin, db).archived:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This service is archived.")


def _archive(row: Promotion | Package, kind: str, archived: bool, admin: dict, db: Session) -> None:
    if row.archived != archived:
        row.archived = archived
        audit.record(db, admin, f"{kind}.{'archived' if archived else 'restored'}", row.name)
        db.commit()


@router.get("/promotions", response_model=list[PromotionRead])
def list_promotions(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    return offers.promotions(db, uuid.UUID(admin["salon_id"]))


@router.post("/promotions", response_model=list[PromotionRead], status_code=status.HTTP_201_CREATED)
def create_promotion(payload: PromotionRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    if payload.service_id is not None:
        _check_service(payload.service_id, admin, db)
    db.add(Promotion(salon_id=uuid.UUID(admin["salon_id"]), **payload.model_dump()))
    audit.record(db, admin, "promotion.created", payload.name)
    db.commit()
    return list_promotions(admin, db)


@router.put("/promotions/{promotion_id}/archived", response_model=list[PromotionRead])
def archive_promotion(
    promotion_id: uuid.UUID, payload: ArchiveRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    _archive(_own(Promotion, promotion_id, admin, db), "promotion", payload.archived, admin, db)
    return list_promotions(admin, db)


@router.get("/packages", response_model=list[PackageRead])
def list_packages(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    return offers.packages(db, uuid.UUID(admin["salon_id"]))


@router.post("/packages", response_model=list[PackageRead], status_code=status.HTTP_201_CREATED)
def create_package(payload: PackageRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    _check_service(payload.service_id, admin, db)
    db.add(Package(salon_id=uuid.UUID(admin["salon_id"]), **payload.model_dump()))
    audit.record(db, admin, "package.created", payload.name)
    db.commit()
    return list_packages(admin, db)


@router.put("/packages/{package_id}/archived", response_model=list[PackageRead])
def archive_package(
    package_id: uuid.UUID, payload: ArchiveRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """Packages already sold can still be used."""
    _archive(_own(Package, package_id, admin, db), "package", payload.archived, admin, db)
    return list_packages(admin, db)
