import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.fields import line
from app.schemas.sale import PaymentMethod

OfferPrice = Annotated[Decimal, Field(gt=0, le=1_000_000, decimal_places=2)]


class PromotionRequest(BaseModel):
    name: line(100)
    percent: int | None = Field(default=None, ge=1, le=100)
    amount: OfferPrice | None = None
    service_id: uuid.UUID | None = None
    first_day: date
    last_day: date
    use_limit: int | None = Field(default=None, ge=1, le=100_000)
    once_per_client: bool = False

    @model_validator(mode="after")
    def makes_sense(self):
        if (self.percent is None) == (self.amount is None):
            raise ValueError("Give the promotion as an amount or as a percentage")
        if self.last_day < self.first_day:
            raise ValueError("The last day is before the first day")
        return self


class PromotionRead(BaseModel):
    id: uuid.UUID
    name: str
    percent: int | None
    amount: float | None
    service_name: str | None  # None for every service
    first_day: date
    last_day: date
    use_limit: int | None
    once_per_client: bool
    archived: bool
    used: int
    state: Literal["active", "coming", "over", "used_up", "ended"]


class PackageRequest(BaseModel):
    name: line(100)
    service_id: uuid.UUID
    visits: int = Field(ge=2, le=100)
    price: OfferPrice
    valid_days: int = Field(ge=1, le=1095)


class PackageRead(BaseModel):
    id: uuid.UUID
    name: str
    service_name: str
    visits: int
    price: float
    valid_days: int
    archived: bool


class SellPackageRequest(BaseModel):
    # The same one again returns the first receipt instead of selling twice.
    request_id: uuid.UUID
    package_id: uuid.UUID
    method: PaymentMethod


class ClientPackageRead(BaseModel):
    id: uuid.UUID
    name: str
    service_name: str
    visits: int
    left: int
    last_day: date
    state: Literal["active", "over", "used_up", "refunded"]


class UsablePromotion(BaseModel):
    id: uuid.UUID
    name: str
    discount: float


class UsablePackage(ClientPackageRead):
    discount: float  # the price of the one service it pays for


class BookingOffers(BaseModel):
    """What can be taken off this booking now."""

    promotions: list[UsablePromotion]
    packages: list[UsablePackage]


class PublicPromotion(BaseModel):
    name: str
    percent: int | None
    amount: float | None
    service_name: str | None
    last_day: date
    once_per_client: bool


class PublicPackage(BaseModel):
    name: str
    service_name: str
    visits: int
    price: float
    valid_days: int
