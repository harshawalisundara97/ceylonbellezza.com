import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, model_validator

_CLOCK = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")


def _clock(value: str) -> str:
    if not _CLOCK.fullmatch(value):
        raise ValueError("Use a 24-hour time such as 09:00")
    return value


ClockTime = Annotated[str, AfterValidator(_clock)]


class DayHours(BaseModel):
    day_of_week: int = Field(ge=0, le=6)  # 0 = Monday
    start_time: ClockTime
    end_time: ClockTime

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def ends_after_start(self):
        if self.end_time <= self.start_time:
            raise ValueError("The end time must be after the start time")
        return self


class WeekHoursRequest(BaseModel):
    """The whole week. A day that is left out is closed."""

    days: list[DayHours] = Field(max_length=7)

    @model_validator(mode="after")
    def one_entry_per_day(self):
        if len({day.day_of_week for day in self.days}) != len(self.days):
            raise ValueError("Each day can only appear once")
        return self
