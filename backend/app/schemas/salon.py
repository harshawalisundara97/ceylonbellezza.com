import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.fields import ImageLink, Phone, line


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


class SalonCreated(SalonRead):
    invitation_link: str
    email_sent: bool


class ModuleToggleRequest(BaseModel):
    gallery: bool
    booking: bool
    contact_form: bool


class StatusUpdateRequest(BaseModel):
    status: Literal["active", "suspended"]


class SalonProfile(BaseModel):
    """What owners can change themselves. The web address (slug) is not one of them: links to it must keep working."""

    name: line(200)
    address: line(300)
    city: line(100)
    phone: Phone | Literal[""]
    cover_image: ImageLink | Literal[""]


class SalonProfileRead(BaseModel):
    slug: str
    status: str
    name: str
    address: str
    city: str
    phone: str
    cover_image: str
    your_role: str  # of the person asking
    your_staff_id: uuid.UUID | None  # set for stylists


class SalonEraseRequest(BaseModel):
    name: str = Field(max_length=200)
