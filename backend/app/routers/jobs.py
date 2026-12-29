"""Work that runs on a schedule. Vercel calls these with the secret in CRON_SECRET (see vercel.json)."""

import hmac
import logging
import time
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app import booking_emails, localtime
from app.config import settings
from app.database import get_db
from app.models import Booking, Salon

logger = logging.getLogger(__name__)
SECONDS_TO_WORK = 200  # Vercel stops a request after 300


def _from_the_schedule(authorization: str = Header(default="")) -> None:
    expected = f"Bearer {settings.cron_secret}"
    if not settings.cron_secret or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not allowed")


router = APIRouter(prefix="/jobs", tags=["jobs"], dependencies=[Depends(_from_the_schedule)], include_in_schema=False)


@router.get("/reminders")
def send_reminders(db: Session = Depends(get_db)):
    """Reminds everyone with a confirmed visit tomorrow. Safe to run again: each visit is reminded once."""
    started = time.monotonic()
    first = localtime.day_start(localtime.today() + timedelta(days=1))
    due = (
        (Booking.scheduled_at >= first) & (Booking.scheduled_at < first + timedelta(days=1))
        & (Booking.status == "confirmed") & (Booking.customer_email != "") & Booking.reminded_for.is_distinct_from(Booking.scheduled_at)
    )
    waiting = [
        row.id for row in db.query(Booking.id).join(Salon, Salon.id == Booking.salon_id)
        .filter(due, Salon.status == "active").order_by(Booking.scheduled_at, Booking.id)
    ]
    sent = failed = left = 0
    for number, booking_id in enumerate(waiting):
        if time.monotonic() - started > SECONDS_TO_WORK:
            left = len(waiting) - number
            break
        # Taken before sending, so two runs at once can't both send it, and a visit just cancelled gets none.
        taken = db.execute(update(Booking).where(Booking.id == booking_id, due).values(reminded_for=Booking.scheduled_at))
        db.commit()
        if taken.rowcount == 0:
            continue
        if booking_emails.visit_tomorrow(db, db.get(Booking, booking_id, populate_existing=True)):
            sent += 1
        else:
            db.execute(update(Booking).where(Booking.id == booking_id).values(reminded_for=None))  # the next run tries again
            db.commit()
            failed += 1
    if failed or left:
        logger.error("reminders not all sent: sent=%d failed=%d left=%d", sent, failed, left)
    return {"sent": sent, "failed": failed, "left": left}
