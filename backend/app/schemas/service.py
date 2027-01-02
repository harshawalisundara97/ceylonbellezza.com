import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from app.schemas.fields import line, text


Price = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
Minutes = Annotated[int, Field(ge=5, le=720)]


class OptionIn(BaseModel):
    id: uuid.UUID | None = None  # of one the service already has
    name: line(60)
    price: Price
    duration_minutes: Minutes


class ServiceCreateRequest(BaseModel):
    name: line(150)
    description: text(1000) = ""
    category: line(100)
    price: Price  # not used when there are options, which have their own
    duration_minutes: Minutes


def _make_sense(options: list[OptionIn]) -> list[OptionIn]:
    if len(options) == 1:
        raise ValueError("Add a second option, or remove the only one")
    if len({option.name.casefold() for option in options}) < len(options):
        raise ValueError("Give each option a different name")
    return options


Options = Annotated[list[OptionIn], Field(max_length=10), AfterValidator(_make_sense)]


class ServiceWithOptionsRequest(ServiceCreateRequest):
    options: Options = []


class ServiceUpdateRequest(ServiceCreateRequest):
    options: Options | None = None  # in order. Left out, they stay as they are


class OptionRead(BaseModel):
    id: uuid.UUID
    name: str
    price: float
    duration_minutes: int

    model_config = {"from_attributes": True}


class ServiceRead(BaseModel):
    id: uuid.UUID
    salon_id: uuid.UUID
    name: str
    description: str
    category: str
    price: float
    duration_minutes: int
    options: list[OptionRead]
    archived: bool

    model_config = {"from_attributes": True}
