import uuid

from pydantic import BaseModel

from app.schemas.hours import DayHours


class AvailabilityCreateRequest(DayHours):
    pass


class AvailabilityUpdateRequest(DayHours):
    pass


class AvailabilityRead(BaseModel):
    id: uuid.UUID
    staff_id: uuid.UUID
    day_of_week: int
    start_time: str
    end_time: str

    model_config = {"from_attributes": True}
