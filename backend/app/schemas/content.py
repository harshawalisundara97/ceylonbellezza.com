import uuid
from typing import Literal

from pydantic import BaseModel

from app.schemas.fields import text

ContentKey = Literal["about_us", "contact_info"]


class ContentBlockUpsertRequest(BaseModel):
    value: text(5000)


class ContentBlockRead(BaseModel):
    id: uuid.UUID
    salon_id: uuid.UUID
    key: str
    value: str

    model_config = {"from_attributes": True}
