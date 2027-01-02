import uuid
from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, EmailStr, Field

from app.booking_rules import MOST_SERVICES
from app.schemas.fields import Phone, line
from app.schemas.review import OwnReviewRead


class Gender(str, Enum):
    male = "male"
    female = "female"
    other = "other"
    child = "child"


BookingStatus = Literal["pending", "confirmed", "completed", "no_show", "cancelled"]


class ChosenService(BaseModel):
    service_id: uuid.UUID
    staff_id: uuid.UUID | None = None  # None for anyone who is free
    option_id: uuid.UUID | None = None  # needed when the service has options


class BookingCreateRequest(ChosenService):
    more_services: list[ChosenService] = Field(default=[], max_length=MOST_SERVICES - 1)  # straight after the first
    scheduled_at: AwareDatetime
    customer_name: line(150)
    customer_phone: Phone
    customer_email: EmailStr
    gender: Gender

    def chosen(self) -> list[ChosenService]:
        return [self, *self.more_services]


class KeptOrNewService(ChosenService):
    id: uuid.UUID | None = None  # of a service the visit already has: it keeps its option, length and price


class SalonBookingCreateRequest(BookingCreateRequest):
    """Entered by the salon, for someone who phoned or walked in."""

    customer_email: EmailStr | Literal[""] = ""


class SalonBookingMoveRequest(BaseModel):
    scheduled_at: AwareDatetime
    staff_id: uuid.UUID | None = None  # for the first service, None for anyone who is free
    # All services the visit should have, in order. Left out, they stay as they are.
    services: list[KeptOrNewService] | None = Field(default=None, min_length=1, max_length=MOST_SERVICES)


class FreeTimesRequest(BaseModel):
    """For a visit with these services, in order."""

    services: list[ChosenService] = Field(min_length=1, max_length=MOST_SERVICES)
    from_date: date | None = None
    days: int = Field(default=14, ge=1, le=31)


class SalonFreeTimesRequest(FreeTimesRequest):
    """The visit can also be one that is already booked."""

    services: list[KeptOrNewService] = Field(min_length=1, max_length=MOST_SERVICES)
    booking_id: uuid.UUID | None = None


class BookingRead(BaseModel):
    id: uuid.UUID
    salon_id: uuid.UUID
    service_id: uuid.UUID
    staff_id: uuid.UUID | None
    customer_name: str
    customer_phone: str
    customer_email: str
    gender: str
    scheduled_at: datetime
    ends_at: datetime
    duration_minutes: int
    price: float
    reference: str
    status: BookingStatus

    model_config = {"from_attributes": True}


class NewBookings(BaseModel):
    waiting: int  # requests that need an answer
    arrived: int  # booked or moved online since the time asked about
    latest: datetime  # to ask about next time


class ClientServiceRead(BaseModel):
    """One service of a visit, as its client sees it."""

    service_name: str
    staff_name: str | None
    starts_at: datetime
    duration_minutes: int
    price: float

    model_config = {"from_attributes": True}


class BookingCreated(BookingRead):
    services: list[ClientServiceRead]
    # Opens the client's own booking page. Only the person who made the booking gets it.
    manage_token: str
    email_sent: bool = False


class ClientBookingRead(BaseModel):
    """What the private link shows. No phone or email, in case the link is passed on."""

    reference: str
    status: BookingStatus
    salon_name: str
    salon_slug: str | None  # None when the salon has no public page
    salon_address: str
    service_name: str  # of every service
    staff_name: str | None  # everyone who does something
    services: list[ClientServiceRead]
    scheduled_at: datetime
    duration_minutes: int
    price: float
    upcoming: bool
    confirms_automatically: bool
    change_until: datetime  # the last moment to cancel or move it online
    can_cancel: bool
    can_move: bool
    can_review: bool
    review: OwnReviewRead | None


class RescheduleRequest(BaseModel):
    scheduled_at: AwareDatetime


class DayAvailability(BaseModel):
    date: date
    times: list[datetime]


class AvailabilityResponse(BaseModel):
    # False when neither the salon nor a stylist for this service has set any hours.
    takes_bookings: bool
    last_date: date
    days: list[DayAvailability]


class BookedServiceRead(BaseModel):
    id: uuid.UUID
    service_id: uuid.UUID
    service_name: str
    staff_id: uuid.UUID | None
    staff_name: str | None
    starts_at: datetime
    ends_at: datetime
    duration_minutes: int
    price: float

    model_config = {"from_attributes": True}


class DashboardBookingRead(BookingRead):
    service_name: str  # of every service
    staff_name: str | None  # everyone who does something
    client_record_id: uuid.UUID | None
    services: list[BookedServiceRead]


class SalonBookingCreated(DashboardBookingRead):
    email_sent: bool = False
    overlaps: bool = False  # a visit that had started was changed, and now a stylist has two at once


class BookingStatusUpdateRequest(BaseModel):
    status: BookingStatus
