"""Tax on receipts, for salons registered for it. Prices include it, so it never changes what a client pays.

The rate and registration number are copied onto each sale, so receipts already given never change. The whole tax counts
on the day of the sale, also when part is owed; a debt written off changes nothing. A refund takes back its share, and
when everything paid was given back or an unpaid sale is undone, all of it. An accountant has not checked this yet (CBZ-130)."""

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app import localtime
from app.models import Sale, TaxSetting

CENT = Decimal("0.01")


def in_force(db: Session, salon_id: uuid.UUID, day: date) -> TaxSetting | None:
    """What counts on this day, or None without tax."""
    found = (
        db.query(TaxSetting).filter(TaxSetting.salon_id == salon_id, TaxSetting.starts_on <= day)
        .order_by(TaxSetting.starts_on.desc()).first()
    )
    return found if found and found.rate else None


def included(total: Decimal, rate: Decimal) -> Decimal:
    """The part of a price with tax in it that is the tax."""
    return (Decimal(total) * rate / (100 + rate)).quantize(CENT, ROUND_HALF_UP)


def put_on(db: Session, sale: Sale) -> None:
    """Call with the salon locked, when the sale is made."""
    setting = in_force(db, sale.salon_id, localtime.today())
    if setting:
        sale.tax_rate, sale.tax_number, sale.tax = setting.rate, setting.registration_number, included(sale.total, setting.rate)


def taken_back(sale: Sale, amount: Decimal, everything: bool) -> Decimal:
    """The tax that goes with this refund, or all that is left of it with the last one. Call before adding the refund."""
    up_to = lambda refunded: (sale.tax * refunded / sale.total).quantize(CENT, ROUND_HALF_UP)
    return (sale.tax if everything else up_to(sale.refunded + amount)) - up_to(sale.refunded)
