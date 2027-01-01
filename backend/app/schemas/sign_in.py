import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, model_validator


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


class SignInRead(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    staff_id: uuid.UUID | None
    must_change_password: bool

    model_config = {"from_attributes": True}


class Invited(SignInRead):
    """Only for whoever invites, and only now: the link is not stored."""

    invitation_link: str
    email_sent: bool
