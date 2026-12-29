import uuid
from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.fields import line
from app.schemas.sale import Price

Count = Annotated[int, Field(ge=0, le=100_000)]


class ProductRequest(BaseModel):
    name: line(150)
    price: Price
    low_stock_at: Count = 0


class ProductCreateRequest(ProductRequest):
    stock: Count = 0


class StockChangeRequest(BaseModel):
    """More or fewer than there were, so a sale made meanwhile isn't lost."""

    change: int = Field(ge=-100_000, le=100_000)
    reason: line(100)


class ProductRead(BaseModel):
    id: uuid.UUID
    name: str
    price: float
    stock: int
    low_stock_at: int
    low: bool
    archived: bool

    model_config = {"from_attributes": True}
