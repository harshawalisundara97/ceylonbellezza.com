import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, model_validator

from app.schemas.fields import NewPassword


class SignInRole(BaseModel):
    role: Literal["owner", "manager", "stylist"]
    staff_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _stylist_is_someone(self):
        if (self.role == "stylist") != (self.staff_id is not None):
            raise ValueError("Choose the team member for a stylist, and for nobody else")
        return self


class SignInCreateRequest(SignInRole):
    email: EmailStr
    password: NewPassword  # temporary: it has to be replaced at the first sign-in


class SignInPasswordRequest(BaseModel):
    password: NewPassword


class SignInRead(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    staff_id: uuid.UUID | None
    must_change_password: bool

    model_config = {"from_attributes": True}
