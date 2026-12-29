import uuid

from pydantic import BaseModel, Field

from app.schemas.fields import ImageLink, line, text


class StaffCreateRequest(BaseModel):
    name: line(150)
    photo_url: ImageLink | None = None
    bio: text(1000) = ""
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
    archived: bool

    model_config = {"from_attributes": True}
