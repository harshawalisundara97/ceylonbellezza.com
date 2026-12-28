import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr

from app.schemas.fields import Phone, line, text
from app.schemas.salon import SalonDetails


class LeadCreateRequest(BaseModel):
    contact_name: line(150)
    contact_phone: Phone
    contact_email: EmailStr
    message: text(2000) = ""


class LeadRead(BaseModel):
    id: uuid.UUID
    contact_name: str
    contact_phone: str
    contact_email: str
    message: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadRejectRequest(BaseModel):
    status: Literal["approved", "rejected"]  # the router only accepts "rejected"


class LeadApproveRequest(SalonDetails):
    pass
