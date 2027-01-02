"""Whether services and stylists can be booked together at a salon."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.booking_rules import MOST_SERVICES, Part
from app.models import Salon, Service, Staff


def check_choice(
    salon: Salon, service_id: uuid.UUID, staff_id: uuid.UUID | None, db: Session, allow_archived_service: bool = False
) -> Service:
    service = db.get(Service, service_id)
    if service is None or service.salon_id != salon.id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Service does not belong to this salon")
    if service.archived and not allow_archived_service:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"{service.name} is no longer offered. Please choose another service."
        )
    if staff_id is not None:
        staff = db.get(Staff, staff_id)
        if staff is None or staff.salon_id != salon.id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Staff member does not belong to this salon"
            )
        if staff.archived or service.id not in staff.service_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"{staff.name} doesn't offer this service"
            )
    return service


def check_visit(salon: Salon, chosen: list[tuple[uuid.UUID, uuid.UUID | None]], db: Session) -> list[Part]:
    """The services of a new visit, in order, each with its stylist or None for anyone."""
    if not 1 <= len(chosen) <= MOST_SERVICES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Choose between 1 and {MOST_SERVICES} services.")
    return [Part.of(check_choice(salon, service_id, staff_id, db), staff_id) for service_id, staff_id in chosen]
