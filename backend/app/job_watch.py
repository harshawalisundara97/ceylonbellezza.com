"""Notices when scheduled work stops, and tells the operator once.

Work that has stopped can't report itself, so ordinary requests look every ten
minutes, after their answer. With no visitors at all nobody is told, but the
operator's System page always shows the last runs.
"""

import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from app import messages
from app.config import settings
from app.database import SessionLocal
from app.email import site_link
from app.models import JobRun

logger = logging.getLogger(__name__)

LOOK_EVERY_SECONDS = 600


@dataclass(frozen=True)
class Job:
    label: str
    late_after: timedelta
    optional: bool = False  # only watched once it has run


JOBS = {
    "reminders": Job("Appointment reminders", timedelta(hours=26)),  # daily: see vercel.json
    "messages": Job("Sending failed emails again", timedelta(hours=1), optional=True),
}

_next_look = 0.0  # for each server


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _save(name: str, **values) -> None:
    with SessionLocal() as db:
        row = insert(JobRun).values(name=name, watched_since=_now(), **values)
        db.execute(row.on_conflict_do_update(index_elements=[JobRun.name], set_=values))
        db.commit()


@contextmanager
def recorded(name: str):
    """Put the work of a scheduled job inside it."""
    try:
        yield
    except Exception:
        _save(name, last_failed_at=_now())
        raise
    _save(name, last_good_at=_now(), told_at=None)


def _is_late(name: str, now: datetime):
    return func.coalesce(JobRun.last_good_at, JobRun.watched_since) < now - JOBS[name].late_after


def check() -> None:
    if not settings.cron_secret:  # nothing is scheduled
        return
    now = _now()
    with SessionLocal() as db:
        for name, job in JOBS.items():
            if not job.optional:
                db.execute(insert(JobRun).values(name=name, watched_since=now).on_conflict_do_nothing())
            # Only one server gets the row, and the email is saved with it.
            late = update(JobRun).where(JobRun.name == name, JobRun.told_at.is_(None), _is_late(name, now)).values(told_at=now)
            if db.execute(late).rowcount and not _tell(db, job):
                db.rollback()
            db.commit()
    messages.send_due(seconds=messages.SECONDS_AFTER_ANSWER)


def _tell(db: Session, job: Job) -> bool:
    logger.error("scheduled work is late: %s", job.label)
    return messages.queue(
        db,
        "job-late",
        settings.alert_email,
        f"Stopped: {job.label.lower()}",
        [f"{job.label} should have run by now. Check the schedule of the API project and its CRON_SECRET.",
         "You get this once. You will hear again only if it runs and then stops another time."],
        button=("Open the System page", site_link("/platform/system")),
    )


def states(db: Session) -> list[dict]:
    now, runs = _now(), {run.name: run for run in db.query(JobRun)}
    return [{"name": name, "label": job.label, **_state(job, runs.get(name), now)} for name, job in JOBS.items()]


def _state(job: Job, run: JobRun | None, now: datetime) -> dict:
    good, failed = (run.last_good_at, run.last_failed_at) if run else (None, None)
    if not settings.cron_secret or (job.optional and run is None):
        state = "off"
    elif run and (good or run.watched_since) < now - job.late_after:
        state = "late"
    elif failed and (good is None or failed > good):
        state = "failed"
    else:
        state = "ok" if good else "never"
    return {"state": state, "last_good_at": good, "last_failed_at": failed}


def _look() -> None:
    try:
        check()
    except Exception as error:  # must never get in the way of a visitor
        logger.error("scheduled work not checked: reason=%s", type(error).__name__)


class WatchJobsMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        global _next_look
        await self.app(scope, receive, send)
        if scope["type"] == "http" and time.monotonic() >= _next_look:
            _next_look = time.monotonic() + LOOK_EVERY_SECONDS
            await run_in_threadpool(_look)
