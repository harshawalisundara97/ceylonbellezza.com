import uuid
from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, EmailStr

from app.schemas.fields import Phone, line
from app.schemas.review import OwnReviewRead


class Gender(str, Enum):
    male = "male"
    female = "female"
    other = "other"
    child = "child"


BookingStatus = Literal["pending", "confirmed", "completed", "no_show", "cancelled"]


class BookingCreateRequest(BaseModel):
    service_id: uuid.UUID
    staff_id: uuid.UUID | None = None
    scheduled_at: AwareDatetime
    customer_name: line(150)
    customer_phone: Phone
    customer_email: EmailStr
    gender: Gender


class SalonBookingCreateRequest(BookingCreateRequest):
    """Entered by the salon, for someone who phoned or walked in."""

    customer_email: EmailStr | Literal[""] = ""


class SalonBookingMoveRequest(BaseModel):
    scheduled_at: AwareDatetime
    staff_id: uuid.UUID | None  # None for anyone who is free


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


class BookingCreated(BookingRead):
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
    service_name: str
    staff_name: str | None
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


class DashboardBookingRead(BookingRead):
    service_name: str
    staff_name: str | None
    client_record_id: uuid.UUID | None


class SalonBookingCreated(DashboardBookingRead):
    email_sent: bool = False


class BookingStatusUpdateRequest(BaseModel):
    status: BookingStatus
