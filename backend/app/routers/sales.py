"""Money taken at the salon. Nothing is charged here: the salon records what it was paid."""

import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit, booking_emails, localtime
from app.auth.dependencies import get_current_salon_admin
from app.booking_rules import lock_salon
from app.database import get_db
from app.models import Booking, Payment, Product, Sale, SaleLine, Service
from app.schemas.sale import MethodTotal, ProductLine, ReceiptSent, RefundRequest, SaleCreateRequest, SaleRead, SalesPeriod

router = APIRouter(prefix="/dashboard/sales", tags=["sales"])

CENT = Decimal("0.01")
MAX_DAYS = 366


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _invalid(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


def _discount(payload: SaleCreateRequest, subtotal: Decimal) -> Decimal:
    if payload.discount_percent:
        return (subtotal * payload.discount_percent / 100).quantize(CENT, ROUND_HALF_UP)
    if payload.discount_amount > subtotal:
        raise _invalid("The discount is more than the price.")
    return payload.discount_amount


def _own_sale(sale_id: uuid.UUID, admin: dict, db: Session) -> Sale:
    sale = db.get(Sale, sale_id)
    if sale is None or sale.salon_id != uuid.UUID(admin["salon_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    return sale


def _booking_to_pay(booking_id: uuid.UUID, salon_id: uuid.UUID, db: Session) -> Booking:
    booking = db.query(Booking).filter(Booking.id == booking_id, Booking.salon_id == salon_id).populate_existing().first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    if booking.status not in ("confirmed", "completed"):
        raise _conflict("Only confirmed or completed bookings can be paid.")
    for earlier in db.query(Sale).filter(Sale.booking_id == booking.id):
        if earlier.refunded < earlier.total:
            raise _conflict(f"This booking is already paid: see receipt {earlier.number}.")
    return booking


def _take_from_stock(item: ProductLine, salon_id: uuid.UUID, db: Session) -> SaleLine:
    """Call with the salon locked."""
    product = db.query(Product).filter(Product.id == item.product_id, Product.salon_id == salon_id).populate_existing().first()
    if product is None or product.archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if product.stock < item.quantity:
        raise _conflict(f"There are only {product.stock} of {product.name} in stock.")
    product.stock -= item.quantity
    return SaleLine(kind="product", name=product.name, quantity=item.quantity, unit_price=product.price, product_id=product.id)


@router.post("", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
def record_sale(payload: SaleCreateRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    # One at a time for each salon: receipt numbers have no gaps, and pressing twice can't charge twice.
    lock_salon(db, salon_id)
    if payload.request_id is not None:
        saved = db.query(Sale).filter(Sale.salon_id == salon_id, Sale.request_id == payload.request_id).first()
        if saved is not None:
            return saved
    booking = _booking_to_pay(payload.booking_id, salon_id, db) if payload.booking_id else None
    staff_id = booking.staff_id if booking else None
    lines = []
    if booking:
        service = db.get(Service, booking.service_id)
        lines.append(SaleLine(kind="service", name=service.name, quantity=1, unit_price=booking.price, staff_id=staff_id))
    lines += [
        SaleLine(kind="extra", name=extra.name, quantity=1, unit_price=extra.price, staff_id=staff_id) for extra in payload.extras
    ]
    lines += [_take_from_stock(item, salon_id, db) for item in payload.products]
    for position, item in enumerate(lines):
        item.position, item.amount = position, item.unit_price * item.quantity
    subtotal = sum(item.amount for item in lines)
    discount = _discount(payload, subtotal)
    total = subtotal - discount
    paid = sum((p.amount for p in payload.payments), Decimal(0))
    if paid != total:
        raise _invalid(f"The payments add up to Rs. {paid:,.2f}, but the total is Rs. {total:,.2f}.")

    last = db.query(func.max(Sale.number)).filter(Sale.salon_id == salon_id).scalar() or 0
    sale = Sale(
        salon_id=salon_id, booking_id=payload.booking_id, request_id=payload.request_id, number=last + 1,
        customer_name=booking.customer_name if booking else payload.customer_name,
        subtotal=subtotal, discount=discount, discount_reason=payload.discount_reason if discount else "", total=total,
        lines=lines,
        payments=[Payment(salon_id=salon_id, kind="payment", method=p.method, amount=p.amount) for p in payload.payments],
    )
    db.add(sale)
    changes = {"total": ["", f"{total:.2f}"]}
    if discount:
        changes["discount"] = ["", f"{discount:.2f}"]
    audit.record(db, admin, "sale.recorded", f"Receipt {sale.number}", changes)
    db.commit()
    return sale


@router.get("", response_model=SalesPeriod)
def list_sales(
    from_date: date | None = None,
    to_date: date | None = None,
    booking_id: uuid.UUID | None = None,
    admin: dict = Depends(get_current_salon_admin),
    db: Session = Depends(get_db),
):
    """Sales of these days in Sri Lanka (today unless given), or every sale for one booking."""
    salon_id = uuid.UUID(admin["salon_id"])
    sales = db.query(Sale).filter(Sale.salon_id == salon_id)
    money = db.query(Payment.method, Payment.kind, func.sum(Payment.amount)).filter(Payment.salon_id == salon_id)
    if booking_id is not None:
        sales = sales.filter(Sale.booking_id == booking_id)
        money = money.join(Sale, Sale.id == Payment.sale_id).filter(Sale.booking_id == booking_id)
    else:
        first = from_date or localtime.today()
        last = to_date or first
        if not 0 <= (last - first).days < MAX_DAYS:
            raise _invalid("Choose a period of up to a year.")
        start, end = localtime.day_start(first), localtime.day_start(last) + timedelta(days=1)
        sales = sales.filter(Sale.created_at >= start, Sale.created_at < end)
        money = money.filter(Payment.created_at >= start, Payment.created_at < end)

    sums: dict[str, dict[str, Decimal]] = {}
    for method, kind, amount in money.group_by(Payment.method, Payment.kind):
        sums.setdefault(method, {})[kind] = amount
    methods = [
        MethodTotal(method=method, taken=found.get("payment", 0), refunded=found.get("refund", 0))
        for method, found in sorted(sums.items())
    ]
    return SalesPeriod(
        sales=[SaleRead.model_validate(sale) for sale in sales.order_by(Sale.number.desc())],
        methods=methods,
        taken=sum(found.get("payment", Decimal(0)) for found in sums.values()),
        refunded=sum(found.get("refund", Decimal(0)) for found in sums.values()),
    )


@router.post("/{sale_id}/refunds", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
def refund_sale(
    sale_id: uuid.UUID, payload: RefundRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    sale = _own_sale(sale_id, admin, db)
    db.refresh(sale)  # another refund may just have been saved
    left = sale.total - sale.refunded
    if payload.amount > left:
        raise _conflict(f"Only Rs. {left:,.2f} of this sale can still be refunded.")
    if payload.restock:
        if payload.amount != left:
            raise _conflict("Products only go back into stock with a full refund.")
        for item in sale.lines:
            if item.product_id:
                product = db.query(Product).filter(Product.id == item.product_id).populate_existing().one()
                product.stock += item.quantity
    before = sale.refunded
    sale.payments.append(
        Payment(salon_id=sale.salon_id, kind="refund", method=payload.method, amount=payload.amount, reason=payload.reason)
    )
    audit.record(
        db, admin, "sale.refunded", f"Receipt {sale.number}", {"refunded": [f"{before:.2f}", f"{before + payload.amount:.2f}"]}
    )
    db.commit()
    return sale


@router.post("/{sale_id}/email", response_model=ReceiptSent)
def email_receipt(sale_id: uuid.UUID, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """To the address on the booking only."""
    sale = _own_sale(sale_id, admin, db)
    booking = db.get(Booking, sale.booking_id) if sale.booking_id else None
    if booking is None or not booking.customer_email:
        raise _conflict("This client has no email address.")
    return ReceiptSent(email_sent=booking_emails.receipt(db, booking, sale))
