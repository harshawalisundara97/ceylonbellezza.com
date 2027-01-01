"""The cash drawer. Owners and managers only, like sales."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit, cash
from app.auth.dependencies import get_current_salon_admin
from app.booking_rules import lock_salon
from app.database import get_db
from app.models import CashDrawer, CashMove
from app.schemas.cash import CashState, CloseRequest, DrawerRead, MoveRequest, OpenRequest

router = APIRouter(prefix="/dashboard/cash", tags=["cash"])

SHOWN = 31
TARGET = "Cash drawer"


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


@router.get("", response_model=CashState)
def read_cash(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    drawer = cash.open_drawer(db, salon_id)
    closed = (
        db.query(CashDrawer).filter(CashDrawer.salon_id == salon_id, CashDrawer.closed_at.is_not(None))
        .order_by(CashDrawer.closed_at.desc()).limit(SHOWN).all()
    )
    return CashState(
        open=cash.read(db, [drawer])[0] if drawer else None, closed=cash.read(db, closed),
        outside=cash.outside(db, closed[0]) if closed and drawer is None else 0,
    )


@router.post("/open", response_model=DrawerRead, status_code=status.HTTP_201_CREATED)
def open_drawer(payload: OpenRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)
    if cash.open_drawer(db, salon_id) is not None:
        raise _conflict("The drawer is already open.")
    drawer = CashDrawer(salon_id=salon_id, opening=payload.opening)
    db.add(drawer)
    audit.record(db, admin, "cash.opened", TARGET, {"opening": ["", f"{payload.opening:.2f}"]})
    db.commit()
    return cash.read(db, [drawer])[0]


@router.post("/moves", response_model=DrawerRead, status_code=status.HTTP_201_CREATED)
def move_cash(payload: MoveRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)
    drawer = cash.open_drawer(db, salon_id)
    if drawer is None:
        raise _conflict("Open the drawer first.")
    there = cash.expected(db, drawer)
    if payload.kind == "out" and payload.amount > there:
        raise _conflict(f"There should only be Rs. {there:,.2f} in the drawer.")
    drawer.moves.append(CashMove(kind=payload.kind, amount=payload.amount, reason=payload.reason))
    audit.record(db, admin, "cash.moved", TARGET, {f"money {payload.kind}": ["", f"{payload.amount:.2f}"], "reason": ["", payload.reason]})
    db.commit()
    return cash.read(db, [drawer])[0]


@router.post("/close", response_model=DrawerRead)
def close_drawer(payload: CloseRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)
    drawer = cash.open_drawer(db, salon_id)
    if drawer is None or drawer.id != payload.drawer_id:
        raise _conflict("This drawer is already closed.")
    expected = cash.expected(db, drawer)
    difference = payload.counted - expected
    if difference and not payload.reason:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"There is Rs. {abs(difference):,.2f} too {'much' if difference > 0 else 'little'}. Count again, or say why.",
        )
    drawer.closed_at, drawer.expected, drawer.counted = datetime.now(timezone.utc), expected, payload.counted
    drawer.reason = payload.reason if difference else ""
    audit.record(db, admin, "cash.closed", TARGET, {"expected": ["", f"{expected:.2f}"], "counted": ["", f"{payload.counted:.2f}"]})
    db.commit()
    return cash.read(db, [drawer])[0]
