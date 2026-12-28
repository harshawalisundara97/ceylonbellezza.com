import uuid

from pydantic import BaseModel

from app.schemas.fields import ImageLink, text


class GalleryItemCreateRequest(BaseModel):
    image_url: ImageLink
    caption: text(300) = ""


class GalleryItemRead(BaseModel):
    id: uuid.UUID
    salon_id: uuid.UUID
    image_url: str
    caption: str

    model_config = {"from_attributes": True}
