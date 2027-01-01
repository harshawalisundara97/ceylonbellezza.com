import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.booking import DashboardBookingRead
from app.schemas.fields import text


class ClientListItem(BaseModel):
    id: uuid.UUID
    name: str
    phone: str
    email: str
    visits: int
    last_visit: datetime | None
    next_visit: datetime | None


class ClientList(BaseModel):
    clients: list[ClientListItem]
    total: int


class PossibleDuplicate(BaseModel):
    id: uuid.UUID
    name: str
    phone: str
    email: str

    model_config = {"from_attributes": True}


class ClientDetail(ClientListItem):
    notes: str
    first_seen: datetime | None  # None before the first booking
    upcoming: int
    cancelled: int
    no_shows: int
    completed_value: float  # at the prices booked
    possible_duplicates: list[PossibleDuplicate]


class ClientBookings(BaseModel):
    bookings: list[DashboardBookingRead]
    total: int


class NotesRequest(BaseModel):
    notes: text(5000)


class MergeRequest(BaseModel):
    other_id: uuid.UUID
