import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.fields import line, text
from app.schemas.sale import Money, Paid


class OpenRequest(BaseModel):
    opening: Money


class MoveRequest(BaseModel):
    kind: Literal["in", "out"]
    amount: Paid
    reason: line(200)


class CloseRequest(BaseModel):
    # The one that was counted, so a page left open can't close a newer one.
    drawer_id: uuid.UUID
    counted: Money
    reason: text(200) = ""


class MoveRead(BaseModel):
    kind: Literal["in", "out"]
    amount: float
    reason: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DrawerRead(BaseModel):
    id: uuid.UUID
    opened_at: datetime
    opening: float
    sales: float  # cash only, as all of these
    refunds: float
    money_in: float
    money_out: float
    expected: float
    closed_at: datetime | None
    counted: float | None
    difference: float | None  # less than nothing when cash is missing
    reason: str
    moves: list[MoveRead]


class CashState(BaseModel):
    open: DrawerRead | None
    closed: list[DrawerRead]  # the newest first
    outside: float  # cash since the last closing that went into no drawer
