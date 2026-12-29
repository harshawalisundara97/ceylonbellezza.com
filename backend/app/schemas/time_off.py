import uuid
from datetime import date

from pydantic import BaseModel, model_validator

from app.schemas.fields import text
from app.schemas.hours import ClockTime


class TimeOffCreateRequest(BaseModel):
    staff_id: uuid.UUID | None = None  # None for the whole salon
    first_day: date
    last_day: date | None = None  # None: every day until it is removed
    start_time: ClockTime | None = None  # leave both out for whole days
    end_time: ClockTime | None = None
    note: text(100) = ""

    @model_validator(mode="after")
    def _in_order(self):
        if self.last_day is not None and self.last_day < self.first_day:
            raise ValueError("The last day can't be before the first")
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("Give both a start and an end time, or neither")
        if self.start_time is not None and self.start_time >= self.end_time:
            raise ValueError("The end time must be after the start time")
        if self.start_time is None and self.last_day is None:
            raise ValueError("Choose a last day")
        return self


class TimeOffRead(BaseModel):
    id: uuid.UUID
    staff_id: uuid.UUID | None
    first_day: date
    last_day: date | None
    start_time: str | None
    end_time: str | None
    note: str

    model_config = {"from_attributes": True}


class TimeOffCreated(TimeOffRead):
    # References of bookings already made in this time. They stay until the salon moves or cancels them.
    bookings_affected: list[str]
