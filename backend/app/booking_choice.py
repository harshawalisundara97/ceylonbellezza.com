"""Whether a service and a stylist can be booked together at a salon."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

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
