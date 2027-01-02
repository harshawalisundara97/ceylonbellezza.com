"""Saving a sale. Call with the salon locked: receipt numbers have no gaps, and pressing twice can't charge twice."""

import uuid

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit, cash, tax
from app.models import Sale


def saved_before(db: Session, salon_id: uuid.UUID, request_id: uuid.UUID | None) -> Sale | None:
    if request_id is None:
        return None
    return db.query(Sale).filter(Sale.salon_id == salon_id, Sale.request_id == request_id).first()


def save(db: Session, admin: dict, sale: Sale) -> Sale:
    sale.number = (db.query(func.max(Sale.number)).filter(Sale.salon_id == sale.salon_id).scalar() or 0) + 1
    tax.put_on(db, sale)
    cash.put_in_drawer(db, sale.salon_id, sale.payments)
    db.add(sale)
    changes = {"total": ["", f"{sale.total:.2f}"]}
    if sale.discount:
        changes["discount"] = ["", f"{sale.discount:.2f}"]
    audit.record(db, admin, "sale.recorded", f"Receipt {sale.number}", changes)
    db.commit()
    return sale
