"""Expenses and commission. Owners and managers only."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_salon_admin
from app.database import get_db
from app.models import Expense, Payment, Sale, SaleLine, Service, Staff
from app.period import Period, period
from app.schemas.finance import (
    CashFlow, CategoryTotal, CommissionRates, ExpenseRead, ExpenseRequest, ServiceRate, ServiceRateRequest, StaffCommission,
    StaffRate, StaffRateRequest,
)

router = APIRouter(prefix="/dashboard", tags=["finance"])


def _own(model, row_id: uuid.UUID, admin: dict, db: Session, name: str):
    row = db.get(model, row_id)
    if row is None or row.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{name} not found")
    return row


@router.get("/expenses", response_model=CashFlow)
def read_cash_flow(days: Period = Depends(period), admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    signed = case((Payment.kind == "refund", -Payment.amount), else_=Payment.amount)
    income = db.query(func.sum(signed)).filter(Payment.salon_id == salon_id, days.includes(Payment.created_at)).scalar() or Decimal(0)
    expenses = (
        db.query(Expense)
        .filter(Expense.salon_id == salon_id, Expense.day.between(days.first, days.last))
        .order_by(Expense.day.desc(), Expense.id).all()
    )
    totals: dict[str, Decimal] = {}
    for expense in expenses:
        totals[expense.category] = totals.get(expense.category, Decimal(0)) + expense.amount
    spent = sum(totals.values(), Decimal(0))
    return CashFlow(
        income=income, spent=spent, left=income - spent,
        categories=[CategoryTotal(category=name, amount=totals[name]) for name in sorted(totals, key=lambda n: -totals[n])],
        expenses=[ExpenseRead.model_validate(expense) for expense in expenses],
    )


def _label(expense: Expense) -> str:
    return f"{expense.category} {expense.day}"


@router.post("/expenses", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def add_expense(payload: ExpenseRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    expense = Expense(salon_id=uuid.UUID(admin["salon_id"]), **payload.model_dump())
    db.add(expense)
    audit.record(db, admin, "expense.added", _label(expense), {"amount": ["", f"{expense.amount:.2f}"]})
    db.commit()
    return expense


@router.put("/expenses/{expense_id}", response_model=ExpenseRead)
def change_expense(
    expense_id: uuid.UUID, payload: ExpenseRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    expense = _own(Expense, expense_id, admin, db, "Expense")
    for field, value in payload.model_dump().items():
        setattr(expense, field, value)
    audit.record(db, admin, "expense.changed", _label(expense), audit.changed_fields(expense))
    db.commit()
    return expense


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense_id: uuid.UUID, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    expense = _own(Expense, expense_id, admin, db, "Expense")
    audit.record(db, admin, "expense.deleted", _label(expense), {"amount": [f"{expense.amount:.2f}", ""]})
    db.delete(expense)
    db.commit()


@router.get("/commission/rates", response_model=CommissionRates)
def list_rates(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    rows = lambda model: db.query(model).filter(model.salon_id == salon_id).order_by(model.archived, model.name)
    return CommissionRates(
        staff=[StaffRate(id=s.id, name=s.name, percent=s.commission_percent, archived=s.archived) for s in rows(Staff)],
        services=[ServiceRate(id=s.id, name=s.name, percent=s.commission_percent, archived=s.archived) for s in rows(Service)],
    )


def _set_rate(row: Staff | Service, percent: Decimal | None, admin: dict, db: Session) -> None:
    shown = lambda value: "" if value is None else f"{value:.2f}"
    if row.commission_percent != percent:
        changes = {"percent": [shown(row.commission_percent), shown(percent)]}
        row.commission_percent = percent
        audit.record(db, admin, "commission.rate", row.name, changes)
        db.commit()


@router.put("/commission/rates/staff/{staff_id}", status_code=status.HTTP_204_NO_CONTENT)
def set_staff_rate(
    staff_id: uuid.UUID, payload: StaffRateRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """For sales from now on."""
    _set_rate(_own(Staff, staff_id, admin, db, "Team member"), payload.percent, admin, db)


@router.put("/commission/rates/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def set_service_rate(
    service_id: uuid.UUID, payload: ServiceRateRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """For sales from now on."""
    _set_rate(_own(Service, service_id, admin, db, "Service"), payload.percent, admin, db)


@router.get("/commission", response_model=list[StaffCommission])
def read_commission(days: Period = Depends(period), admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """From sales made on these days, less what was taken back by refunds given on these days."""
    salon_id = uuid.UUID(admin["salon_id"])
    earned = {
        staff_id: (sales, amount)
        for staff_id, sales, amount in db.query(SaleLine.staff_id, func.count(SaleLine.sale_id.distinct()), func.sum(SaleLine.commission))
        .join(Sale, Sale.id == SaleLine.sale_id)
        .filter(Sale.salon_id == salon_id, days.includes(Sale.created_at), SaleLine.staff_id.is_not(None))
        .group_by(SaleLine.staff_id)
    }
    # The first line of a paid booking is its service, and names the stylist.
    back = dict(
        db.query(SaleLine.staff_id, func.sum(Payment.commission))
        .join(Payment, (Payment.sale_id == SaleLine.sale_id) & (SaleLine.position == 0))
        .filter(Payment.salon_id == salon_id, Payment.kind == "refund", days.includes(Payment.created_at), SaleLine.staff_id.is_not(None))
        .group_by(SaleLine.staff_id).all()
    )
    team = db.query(Staff).filter(Staff.id.in_(earned.keys() | back.keys())).order_by(Staff.name)
    rows = []
    for member in team:
        sales, given = earned.get(member.id, (0, Decimal(0)))
        lost = back.get(member.id, Decimal(0))
        rows.append(StaffCommission(staff_id=member.id, name=member.name, sales=sales, earned=given, taken_back=lost, due=given - lost))
    return rows
