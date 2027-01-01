"""Whether the work behind the scenes is going well. For operators."""

from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import job_watch, messages
from app.auth.dependencies import get_current_platform_admin
from app.database import get_db
from app.models import Message

router = APIRouter(prefix="/admin/system", tags=["system"], dependencies=[Depends(get_current_platform_admin)])


class JobState(BaseModel):
    name: str
    label: str
    state: Literal["ok", "late", "failed", "never", "off"]
    last_good_at: datetime | None
    last_failed_at: datetime | None


class EmailCounts(BaseModel):
    waiting: int
    given_up: int  # in the last 7 days


class SystemRead(BaseModel):
    jobs: list[JobState]
    emails: EmailCounts


@router.get("", response_model=SystemRead)
def read_system(db: Session = Depends(get_db)):
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    given_up = db.query(Message).filter(Message.status == "failed", Message.created_at > week_ago).count()
    return {"jobs": job_watch.states(db), "emails": {"waiting": messages.waiting(db), "given_up": given_up}}
