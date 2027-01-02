"""Whether services and stylists can be booked together at a salon."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.booking_rules import MOST_SERVICES, Part
from app.models import Salon, Service, Staff
from app.schemas.booking import ChosenService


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


def choose(salon: Salon, choice: ChosenService, db: Session) -> Part:
    """A service for a new booking or sale, as it is offered now. One with options needs one of them."""
    service = check_choice(salon, choice.service_id, choice.staff_id, db)
    if service.options and choice.option_id is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Choose an option for {service.name}.")
    option = next((option for option in service.options if option.id == choice.option_id), None)
    if choice.option_id is not None and option is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"That option of {service.name} is no longer offered. Please choose again."
        )
    return Part.of(service, choice.staff_id, option)


def check_visit(salon: Salon, chosen: list[ChosenService], db: Session) -> list[Part]:
    """The services of a new visit, in order."""
    if not 1 <= len(chosen) <= MOST_SERVICES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Choose between 1 and {MOST_SERVICES} services.")
    return [choose(salon, choice, db) for choice in chosen]
