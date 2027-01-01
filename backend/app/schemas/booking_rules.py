from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.booking_rules import MOST_DAYS_AHEAD
from app.models import Salon

WEEK = 7 * 24


class BookingRules(BaseModel):
    """What clients can do online. The salon itself is not held to them."""

    notice_hours: int = Field(ge=0, le=WEEK)
    days_ahead: int = Field(ge=7, le=MOST_DAYS_AHEAD)
    change_notice_hours: int = Field(ge=0, le=WEEK)
    confirms_automatically: bool = False

    @model_validator(mode="after")
    def leaves_time_to_book(self) -> Self:
        if self.days_ahead * 24 - self.notice_hours < 24:
            raise ValueError("Clients could not book anything. Choose a shorter notice or let them book further ahead.")
        return self

    @classmethod
    def of(cls, salon: Salon) -> Self:
        return cls(
            notice_hours=salon.booking_notice_hours,
            days_ahead=salon.booking_days_ahead,
            change_notice_hours=salon.change_notice_hours,
            confirms_automatically=salon.confirms_automatically,
        )
