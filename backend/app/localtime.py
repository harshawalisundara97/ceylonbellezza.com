"""Salon time. Every salon is in Sri Lanka; the database and servers use UTC."""

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

SALON_TZ = ZoneInfo("Asia/Colombo")


def today() -> date:
    return datetime.now(SALON_TZ).date()


def day_start(day: date) -> datetime:
    """Midnight in Sri Lanka at the start of this day, as UTC."""
    return datetime.combine(day, time.min, SALON_TZ).astimezone(timezone.utc)
