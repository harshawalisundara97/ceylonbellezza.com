import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.fields import line, text

PaymentMethod = Literal["cash", "card", "bank_transfer", "other"]
Money = Annotated[Decimal, Field(ge=0, le=100_000_000, decimal_places=2)]
Paid = Annotated[Decimal, Field(gt=0, le=100_000_000, decimal_places=2)]
Price = Annotated[Decimal, Field(ge=0, le=1_000_000, decimal_places=2)]


class ExtraLine(BaseModel):
    """Something added on the day, such as more for long hair."""

    name: line(150)
    price: Price


class BookingExtra(ExtraLine):
    booked_service_id: uuid.UUID | None = None  # which service of the visit it goes with. The first one if left out


class ServiceLine(BaseModel):
    """A service for someone without a booking, and who did it."""

    service_id: uuid.UUID
    staff_id: uuid.UUID | None = None
    extras: list[ExtraLine] = Field(default=[], max_length=10)


class ProductLine(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=1000)


class PaymentIn(BaseModel):
    method: PaymentMethod
    amount: Paid


class SaleCreateRequest(BaseModel):
    # The same one again returns the first receipt instead of selling twice.
    request_id: uuid.UUID | None = None
    # Left out for someone who walked in.
    booking_id: uuid.UUID | None = None
    customer_name: text(150) = ""
    client_id: uuid.UUID | None = None  # for someone who walked in and is known. A booking has its own
    # The client pays the rest another day. Without it, payments that don't add up are refused as a mistake.
    rest_later: bool = False
    services: list[ServiceLine] = Field(default=[], max_length=20)
    extras: list[BookingExtra] = Field(default=[], max_length=20)
    products: list[ProductLine] = Field(default=[], max_length=50)
    discount_amount: Money = Decimal(0)
    discount_percent: int = Field(default=0, ge=0, le=100)
    discount_reason: text(100) = ""
    # Instead of a discount. The server works out what they take off each service.
    promotion_id: uuid.UUID | None = None
    used_package_id: uuid.UUID | None = None
    payments: list[PaymentIn] = Field(max_length=10)

    @model_validator(mode="after")
    def one_discount(self):
        if self.discount_amount and self.discount_percent:
            raise ValueError("Give the discount as an amount or as a percentage, not both")
        offers = [self.promotion_id is not None, self.used_package_id is not None]
        if sum(offers) + bool(self.discount_amount or self.discount_percent) > 1:
            raise ValueError("Choose a discount, a promotion or a package, not several")
        if any(offers) and self.booking_id is None:
            raise ValueError("Promotions and packages are for bookings")
        if self.booking_id is not None and self.services:
            raise ValueError("A booking has its own services. Change them on the booking, or add an extra")
        if self.booking_id is not None and self.client_id is not None:
            raise ValueError("A booking has its own client")
        if self.booking_id is None and not self.products and not self.services:
            raise ValueError("Choose a service or a product")
        ids = [item.product_id for item in self.products]
        if len(set(ids)) != len(ids):
            raise ValueError("Give each product once, with its quantity")
        return self


class LaterPayment(PaymentIn):
    # The same one again counts once.
    request_id: uuid.UUID | None = None


class WriteOffRequest(BaseModel):
    reason: line(200)


class RefundRequest(BaseModel):
    method: PaymentMethod
    amount: Paid
    reason: line(200)
    # Only with the refund that gives back all that was paid. Otherwise the stock is changed on the product.
    restock: bool = False


class CancelRequest(BaseModel):
    """For a sale where nothing was paid, so there is nothing to refund."""

    reason: line(200)
    restock: bool = False


class SaleLineRead(BaseModel):
    kind: str
    name: str
    quantity: int
    unit_price: float
    amount: float

    model_config = {"from_attributes": True}


class PaymentRead(BaseModel):
    kind: Literal["payment", "refund"]
    method: PaymentMethod
    amount: float
    reason: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SaleRead(BaseModel):
    id: uuid.UUID
    booking_id: uuid.UUID | None
    number: int
    customer_name: str
    subtotal: float
    discount: float
    discount_reason: str
    total: float
    paid: float  # before refunds
    refunded: float
    owed: float
    written_off: float
    tax_rate: float  # percent. 0 without tax
    tax_number: str
    tax: float  # in the total, before refunds
    tax_back: float
    cancelled: bool
    created_at: datetime
    lines: list[SaleLineRead]
    payments: list[PaymentRead]

    model_config = {"from_attributes": True}


class OwedSale(BaseModel):
    client_id: uuid.UUID | None  # None when the client was deleted
    phone: str
    days: int  # since it was sold
    sale: SaleRead


class MoneyOwed(BaseModel):
    total: float
    sales: list[OwedSale]  # the oldest first


class MethodTotal(BaseModel):
    method: PaymentMethod
    taken: float
    refunded: float


class SalesPeriod(BaseModel):
    sales: list[SaleRead]
    # By the day money moved, so a refund counts on the day it was given.
    methods: list[MethodTotal]
    taken: float
    refunded: float


class ReceiptSent(BaseModel):
    email_sent: bool
