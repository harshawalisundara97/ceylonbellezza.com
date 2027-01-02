import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app import audit, localtime, tax
from app.auth.dependencies import get_current_salon_admin, get_salon_owner
from app.booking_rules import lock_salon
from app.csv_file import csv_file
from app.database import get_db
from app.models import Payment, Sale, TaxSetting
from app.period import Period, period
from app.schemas.tax import TaxChange, TaxSettings

router = APIRouter(prefix="/dashboard/tax", tags=["tax"])


def _settings(db: Session, salon_id: uuid.UUID) -> TaxSettings:
    entries = db.query(TaxSetting).filter(TaxSetting.salon_id == salon_id).order_by(TaxSetting.starts_on.desc()).all()
    return TaxSettings(now=tax.in_force(db, salon_id, localtime.today()), entries=entries)


def _not_past(day: date) -> None:
    if day < localtime.today():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This can only change from today on.")


def _entry(db: Session, salon_id: uuid.UUID, day: date) -> TaxSetting | None:
    return db.query(TaxSetting).filter(TaxSetting.salon_id == salon_id, TaxSetting.starts_on == day).first()


@router.get("", response_model=TaxSettings)
def read_tax(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    return _settings(db, uuid.UUID(admin["salon_id"]))


@router.put("", response_model=TaxSettings)
def save_tax(payload: TaxChange, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    """From a day on, today or later. Receipts already given keep what is on them."""
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)  # a sale made at this moment has either the old or the new one
    _not_past(payload.starts_on)
    entry = _entry(db, salon_id, payload.starts_on)
    before = (f"{entry.rate:.2f}", entry.registration_number) if entry else ("", "")
    if entry is None:
        entry = TaxSetting(salon_id=salon_id, starts_on=payload.starts_on)
        db.add(entry)
    entry.rate, entry.registration_number = payload.rate, payload.registration_number
    after = (f"{payload.rate:.2f}", payload.registration_number)
    changes = {name: [old, new] for name, old, new in zip(("rate", "registration_number"), before, after) if old != new}
    if changes:
        audit.record(db, admin, "tax.changed", f"From {payload.starts_on}", changes)
    db.commit()
    return _settings(db, salon_id)


@router.delete("/{starts_on}", response_model=TaxSettings)
def remove_planned_tax(starts_on: date, admin: dict = Depends(get_salon_owner), db: Session = Depends(get_db)):
    """Only an entry that has yet to start. One that counts already is ended by another."""
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)
    entry = _entry(db, salon_id, starts_on)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nothing starts on this day")
    if starts_on <= localtime.today():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This already counts. Add a change from today on instead.")
    audit.record(db, admin, "tax.removed", f"From {starts_on}", {"rate": [f"{entry.rate:.2f}", ""]})
    db.delete(entry)
    db.commit()
    return _settings(db, salon_id)


def _value_back(sale: Sale, refund: Payment) -> Decimal:
    """What this refund takes off the sale. The one that ends a sale also ends what was still owed on it."""
    earlier = [p for p in sale.payments if p.kind == "refund" and p.id != refund.id]
    ends_it = sale.cancelled and all(p.created_at < refund.created_at for p in earlier)
    return sale.total - sum((p.amount for p in earlier), Decimal(0)) if ends_it else refund.amount


@router.get("/receipts.csv")
def export_receipts(days: Period = Depends(period), admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """Every receipt with tax, for the salon's accounts. A refund is a row of its own, on the day it was given, so a month
    that was handed in never changes. Clients are left out: a sale is named by its receipt number."""
    salon_id = uuid.UUID(admin["salon_id"])
    taxed = db.query(Sale).filter(Sale.salon_id == salon_id, Sale.tax_rate > 0)
    refunds = (
        db.query(Sale, Payment).join(Payment, Payment.sale_id == Sale.id)
        .filter(Sale.salon_id == salon_id, Sale.tax_rate > 0, Payment.kind == "refund", days.includes(Payment.created_at))
    )
    found = [(sale.created_at, sale, "Sale", sale.total, sale.tax) for sale in taxed.filter(days.includes(Sale.created_at))]
    found += [(refund.created_at, sale, "Refund", -_value_back(sale, refund), -refund.tax) for sale, refund in refunds]
    found += [(sale.undone_at, sale, "Undone", -sale.total, -sale.tax) for sale in taxed.filter(days.includes(Sale.undone_at))]
    header = ["Day", "Time", "Receipt", "Type", "Total with tax", "Without tax", "Tax rate (%)", "Tax", "Tax registration number"]
    rows = []
    for moment, sale, kind, total, part in sorted(found, key=lambda row: (row[0], row[1].number)):
        when = moment.astimezone(localtime.SALON_TZ)
        # Numbers, not text: csv_file would protect text that starts with a minus.
        money = [total, total - part, sale.tax_rate, part]
        rows.append([f"{when:%Y-%m-%d}", f"{when:%H:%M}", sale.number, kind, *money, sale.tax_number])
    name = f"tax-{days.first}-to-{days.last}.csv"
    return Response(
        csv_file(header, rows), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )
