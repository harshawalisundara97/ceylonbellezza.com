import uuid
from datetime import date, datetime
from enum import Enum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, EmailStr

from app.schemas.fields import Phone, line


class Gender(str, Enum):
    male = "male"
    female = "female"
    other = "other"
    child = "child"


BookingStatus = Literal["pending", "confirmed", "completed", "cancelled"]


class BookingCreateRequest(BaseModel):
    service_id: uuid.UUID
    staff_id: uuid.UUID | None = None
    scheduled_at: AwareDatetime
    customer_name: line(150)
    customer_phone: Phone
    customer_email: EmailStr
    gender: Gender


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


class BookingCreated(BookingRead):
    email_sent: bool = False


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


class BookingStatusUpdateRequest(BaseModel):
    status: BookingStatus
