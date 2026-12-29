import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.fields import text


class ReviewCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: text(1000) = ""


class OwnReviewRead(BaseModel):
    rating: int
    comment: str

    model_config = {"from_attributes": True}


class PublicReviewRead(BaseModel):
    id: uuid.UUID
    author: str
    rating: int
    comment: str
    service_name: str
    created_at: datetime


class PublicReviewPage(BaseModel):
    reviews: list[PublicReviewRead]
    total: int


class ReviewForOperator(PublicReviewRead):
    salon_name: str
    salon_slug: str
    booking_reference: str
    hidden: bool


class ReviewVisibilityRequest(BaseModel):
    hidden: bool
