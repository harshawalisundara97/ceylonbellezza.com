"""A choice of days in Sri Lanka, as the reports take it."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status

from app import localtime

MAX_DAYS = 366


@dataclass
class Period:
    first: date
    last: date
    start: datetime
    end: datetime  # exclusive

    def includes(self, moment):
        """A condition on a time column."""
        return (moment >= self.start) & (moment < self.end)


def period(from_date: date | None = None, to_date: date | None = None) -> Period:
    """Today unless given. Usable as a dependency."""
    first = from_date or localtime.today()
    last = to_date or first
    if not 0 <= (last - first).days < MAX_DAYS or not 2000 <= first.year < 2100:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a period of up to a year.")
    return Period(first, last, localtime.day_start(first), localtime.day_start(last) + timedelta(days=1))
