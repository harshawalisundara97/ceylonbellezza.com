from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class SignInLinkRequest(BaseModel):
    email: EmailStr = Field(max_length=255)


class ClientSignInRequest(BaseModel):
    token: str = Field(max_length=1000)


class ClientSession(BaseModel):
    access_token: str


class ClientRead(BaseModel):
    email: str


class ClientHistoryItem(BaseModel):
    reference: str
    status: str
    salon_name: str
    service_name: str
    scheduled_at: datetime
    price: float
    token: str  # opens the booking, like the link in its emails


class ClientHistory(BaseModel):
    bookings: list[ClientHistoryItem]
    total: int
