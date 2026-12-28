import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_platform_admin
from app.database import get_db
from app.models import AuditEntry, Salon

router = APIRouter(prefix="/admin/audit", tags=["audit"], dependencies=[Depends(get_current_platform_admin)])


class AuditEntryRead(BaseModel):
    id: int
    at: datetime
    actor_role: str
    actor_email: str
    salon_name: str | None
    action: str
    target: str
    changes: dict


@router.get("", response_model=list[AuditEntryRead])
def list_entries(
    before: int | None = None,
    salon_id: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Newest first. Pass the last id as `before` for the next page."""
    query = db.query(AuditEntry, Salon.name).outerjoin(Salon, Salon.id == AuditEntry.salon_id)
    if before is not None:
        query = query.filter(AuditEntry.id < before)
    if salon_id is not None:
        query = query.filter(AuditEntry.salon_id == salon_id)
    return [
        AuditEntryRead(
            id=entry.id, at=entry.at, actor_role=entry.actor_role, actor_email=entry.actor_email,
            salon_name=salon_name, action=entry.action, target=entry.target, changes=entry.changes,
        )
        for entry, salon_name in query.order_by(AuditEntry.id.desc()).limit(limit)
    ]
