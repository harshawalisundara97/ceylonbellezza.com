"""Records what owners and operators change.

Call `record` before the commit that saves the change, so both are saved
together. Never pass passwords or anything about a client: a booking is
named by its reference.
"""

import uuid

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.models import AuditEntry, PlatformAdmin, SalonAdmin

MAX_VALUE = 100


def _short(value) -> str:
    text = str(value)
    return text if len(text) <= MAX_VALUE else text[:MAX_VALUE] + "…"


def changed_fields(row) -> dict[str, list[str]]:
    """{field: [before, after]} for what has been set on this row but not saved yet."""
    state = inspect(row)
    found = {}
    for column in state.mapper.column_attrs:
        history = state.attrs[column.key].load_history()
        if history.added and history.deleted and history.added[0] != history.deleted[0]:
            found[column.key] = [_short(history.deleted[0]), _short(history.added[0])]
    return found


def actor(account: PlatformAdmin | SalonAdmin) -> dict:
    in_salon = isinstance(account, SalonAdmin)
    return {
        "id": str(account.id),
        "email": account.email,
        "role": "salon_admin" if in_salon else "platform_admin",
        **(
            {
                "salon_id": str(account.salon_id),
                "salon_role": account.role,
                "staff_id": str(account.staff_id) if account.staff_id else None,
            }
            if in_salon
            else {}
        ),
    }


def record(
    db: Session, admin: dict, action: str, target: str = "", changes: dict | None = None, salon_id: uuid.UUID | None = None
) -> None:
    """`admin` is what the sign-in dependencies return. Owners' entries are filed under their own salon."""
    own_salon = admin.get("salon_id")
    db.add(
        AuditEntry(
            actor_role=admin["role"],
            actor_id=uuid.UUID(admin["id"]),
            actor_email=admin["email"],
            salon_id=uuid.UUID(own_salon) if own_salon else salon_id,
            action=action,
            target=target[:200],
            changes=changes or {},
        )
    )
