import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.fields import NewPassword, line


class SalonDetails(BaseModel):
    # Part of the salon's web address.
    slug: str = Field(max_length=120, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    name: line(200)
    category: Literal["mens", "womens", "unisex"]
    address: line(300)
    city: line(100)
    latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)


class SalonCreateRequest(SalonDetails):
    admin_email: EmailStr
    admin_password: NewPassword


class SalonRead(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    address: str
    city: str
    latitude: float | None
    longitude: float | None
    status: str
    enabled_modules: dict
    template_settings: dict

    model_config = {"from_attributes": True}


class ModuleToggleRequest(BaseModel):
    gallery: bool
    booking: bool
    contact_form: bool


class StatusUpdateRequest(BaseModel):
    status: Literal["active", "suspended"]
