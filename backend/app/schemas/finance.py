import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.fields import text
from app.schemas.sale import Paid

ExpenseCategory = Literal["rent", "wages", "supplies", "utilities", "marketing", "other"]
Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]


class ExpenseRequest(BaseModel):
    day: Annotated[date, Field(ge=date(2000, 1, 1), lt=date(2100, 1, 1))]
    category: ExpenseCategory
    description: text(200) = ""
    amount: Paid


class ExpenseRead(BaseModel):
    id: uuid.UUID
    day: date
    category: ExpenseCategory
    description: str
    amount: float

    model_config = {"from_attributes": True}


class CategoryTotal(BaseModel):
    category: ExpenseCategory
    amount: float


class CashFlow(BaseModel):
    """Money that came in and went out on these days. Refunds are already taken off the income."""

    income: float
    spent: float
    left: float
    categories: list[CategoryTotal]
    expenses: list[ExpenseRead]


class StaffRate(BaseModel):
    id: uuid.UUID
    name: str
    percent: float
    archived: bool


class ServiceRate(BaseModel):
    id: uuid.UUID
    name: str
    percent: float | None  # None: the stylist's own rate
    archived: bool


class CommissionRates(BaseModel):
    staff: list[StaffRate]
    services: list[ServiceRate]


class StaffRateRequest(BaseModel):
    percent: Percent


class ServiceRateRequest(BaseModel):
    percent: Percent | None


class StaffCommission(BaseModel):
    staff_id: uuid.UUID
    name: str
    sales: int
    earned: float
    taken_back: float  # with refunds given on these days
    due: float
