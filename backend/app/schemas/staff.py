import uuid

from pydantic import BaseModel, Field

from app.schemas.fields import line


class StaffCreateRequest(BaseModel):
    name: line(150)
    photo_url: str | None = Field(default=None, max_length=500)
    bio: str = Field(default="", max_length=1000)
    # Left out: every service when adding someone, no change when editing.
    service_ids: list[uuid.UUID] | None = Field(default=None, max_length=500)


class StaffUpdateRequest(StaffCreateRequest):
    pass


class StaffRead(BaseModel):
    id: uuid.UUID
    salon_id: uuid.UUID
    name: str
    photo_url: str | None
    bio: str
    service_ids: list[uuid.UUID]

    model_config = {"from_attributes": True}
