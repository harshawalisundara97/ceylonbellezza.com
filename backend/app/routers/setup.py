import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_platform_admin, get_current_salon_admin
from app.database import get_db
from app.models import Salon
from app.schemas.setup import SetupRead, StuckSalon
from app.setup import setups

router = APIRouter(tags=["setup"])


@router.get("/dashboard/setup", response_model=SetupRead)
def read_setup(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon = db.get(Salon, uuid.UUID(admin["salon_id"]))
    return setups(db, [salon])[salon.id]


@router.get("/admin/salons/setup", response_model=list[StuckSalon], dependencies=[Depends(get_current_platform_admin)])
def list_stuck_salons(db: Session = Depends(get_db)):
    """Listed salons that should take online bookings, but can't."""
    salons = [salon for salon in db.query(Salon).filter(Salon.status == "active") if salon.has_module("booking")]
    return [{"salon_id": salon_id, "missing": setup.missing} for salon_id, setup in setups(db, salons).items() if not setup.ready]
