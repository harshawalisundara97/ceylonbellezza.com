"""The cash drawer. Call with the salon locked when something changes, so that no payment slips past a closing."""

import uuid
from decimal import Decimal

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models import CashDrawer, Payment
from app.schemas.cash import DrawerRead, MoveRead

SIGNED = case((Payment.kind == "refund", -Payment.amount), else_=Payment.amount)


def open_drawer(db: Session, salon_id: uuid.UUID) -> CashDrawer | None:
    return db.query(CashDrawer).filter(CashDrawer.salon_id == salon_id, CashDrawer.closed_at.is_(None)).first()


def put_in_drawer(db: Session, salon_id: uuid.UUID, payments: list[Payment]) -> None:
    """Cash goes into the open drawer, or comes out of it. Without one it is only recorded as paid."""
    cash = [payment for payment in payments if payment.method == "cash"]
    drawer = open_drawer(db, salon_id) if cash else None
    for payment in cash:
        payment.drawer_id = drawer.id if drawer else None


def read(db: Session, drawers: list[CashDrawer]) -> list[DrawerRead]:
    paid: dict[tuple[uuid.UUID, str], Decimal] = {
        (drawer_id, kind): amount
        for drawer_id, kind, amount in db.query(Payment.drawer_id, Payment.kind, func.sum(Payment.amount))
        .filter(Payment.drawer_id.in_([drawer.id for drawer in drawers])).group_by(Payment.drawer_id, Payment.kind)
    }
    found = []
    for drawer in drawers:
        sales, refunds = (paid.get((drawer.id, kind), Decimal(0)) for kind in ("payment", "refund"))
        money_in, money_out = (sum((m.amount for m in drawer.moves if m.kind == kind), Decimal(0)) for kind in ("in", "out"))
        expected = drawer.opening + sales - refunds + money_in - money_out if drawer.expected is None else drawer.expected
        found.append(DrawerRead(
            id=drawer.id, opened_at=drawer.opened_at, opening=drawer.opening, sales=sales, refunds=refunds,
            money_in=money_in, money_out=money_out, expected=expected, closed_at=drawer.closed_at, counted=drawer.counted,
            difference=None if drawer.counted is None else drawer.counted - expected, reason=drawer.reason,
            moves=[MoveRead.model_validate(move) for move in drawer.moves],
        ))
    return found


def expected(db: Session, drawer: CashDrawer) -> Decimal:
    paid = db.query(func.sum(SIGNED)).filter(Payment.drawer_id == drawer.id).scalar() or Decimal(0)
    return drawer.opening + paid + sum((m.amount if m.kind == "in" else -m.amount for m in drawer.moves), Decimal(0))


def outside(db: Session, last: CashDrawer) -> Decimal:
    """Cash since this closing that went into no drawer."""
    since = db.query(func.sum(SIGNED)).filter(
        Payment.salon_id == last.salon_id, Payment.method == "cash", Payment.drawer_id.is_(None), Payment.created_at > last.closed_at
    )
    return since.scalar() or Decimal(0)
