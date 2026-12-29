import uuid

from pydantic import BaseModel, Field

from app.schemas.fields import line, text


class ServiceCreateRequest(BaseModel):
    name: line(150)
    description: text(1000) = ""
    category: line(100)
    price: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    duration_minutes: int = Field(ge=5, le=720)


class ServiceUpdateRequest(ServiceCreateRequest):
    pass


class ServiceRead(BaseModel):
    id: uuid.UUID
    salon_id: uuid.UUID
    name: str
    description: str
    category: str
    price: float
    duration_minutes: int
    archived: bool

    model_config = {"from_attributes": True}
