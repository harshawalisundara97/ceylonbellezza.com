"""Money taken at the salon. Nothing is charged here: the salon records what it was paid."""

import uuid
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit, booking_emails, cash, client_records, commission, localtime, offers, receipts, tax
from app.auth.dependencies import get_current_salon_admin
from app.booking_choice import choose
from app.booking_rules import lock_salon
from app.database import get_db
from app.period import period
from app.models import Booking, ClientPackage, ClientRecord, Payment, Product, Promotion, Sale, SaleLine, Salon, Service, Staff
from app.models.service import name_with_option
from app.schemas.offer import BookingOffers
from app.schemas.sale import (
    BookingExtra, CancelRequest, LaterPayment, MethodTotal, MoneyOwed, OwedSale, ProductLine, ReceiptSent, RefundRequest, SaleCreateRequest, SaleRead,
    SalesPeriod, WriteOffRequest,
)

router = APIRouter(prefix="/dashboard/sales", tags=["sales"])

CENT = Decimal("0.01")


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


def _offer(payload: SaleCreateRequest, booking: Booking, db: Session) -> tuple[list[Decimal], str]:
    """What the promotion or package takes off each service, and its name."""
    if payload.promotion_id is not None:
        offer, work_out, kind = db.get(Promotion, payload.promotion_id), offers.promotion_discounts, "Promotion"
    else:
        offer, work_out, kind = db.get(ClientPackage, payload.used_package_id), offers.package_discounts, "Package"
    if offer is None or offer.salon_id != booking.salon_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{kind} not found")
    db.refresh(offer)  # it may have ended while this waited for its turn
    try:
        return work_out(db, offer, booking), offer.name
    except offers.NotUsable as reason:
        raise _conflict(str(reason))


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
        if not earlier.cancelled:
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


def _client(payload: SaleCreateRequest, booking: Booking | None, salon_id: uuid.UUID, db: Session) -> ClientRecord | None:
    """Call with the salon locked."""
    if booking is not None:
        if booking.client_record_id is None and booking.customer_phone:
            client_records.attach(db, booking)  # from before there were records
        return db.get(ClientRecord, booking.client_record_id) if booking.client_record_id else None
    if payload.client_id is None:
        return None
    record = db.query(ClientRecord).filter(ClientRecord.id == payload.client_id, ClientRecord.salon_id == salon_id).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client not found")
    return record


def _booked_lines(booking: Booking, extras: list[BookingExtra]) -> list[tuple[SaleLine, Service]]:
    """A line for each service of the visit, then its extras, all for the stylist who did it."""
    known = {part.id for part in booking.services}
    if any(extra.booked_service_id not in {None, *known} for extra in extras):
        raise _conflict("This booking has just been changed. Close it and open it again.")
    lines = []
    for part in booking.services:
        lines.append((SaleLine(kind="service", name=part.service_name, quantity=1, unit_price=part.price, staff_id=part.staff_id), part.service))
        lines += [
            (SaleLine(kind="extra", name=extra.name, quantity=1, unit_price=extra.price, staff_id=part.staff_id), part.service)
            for extra in extras if (extra.booked_service_id or booking.services[0].id) == part.id
        ]
    return lines


@router.post("", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
def record_sale(payload: SaleCreateRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    salon_id = uuid.UUID(admin["salon_id"])
    # One at a time for each salon: receipt numbers have no gaps, and pressing twice can't charge twice.
    lock_salon(db, salon_id)
    saved = receipts.saved_before(db, salon_id, payload.request_id)
    if saved is not None:
        return saved
    booking = _booking_to_pay(payload.booking_id, salon_id, db) if payload.booking_id else None
    earning = _booked_lines(booking, payload.extras) if booking else []  # each line with the service whose rate counts
    lines = [item for item, _ in earning] or [SaleLine(kind="extra", name=e.name, quantity=1, unit_price=e.price) for e in payload.extras]
    for chosen in payload.services:
        part = choose(db.get(Salon, salon_id), chosen, db)
        service = db.get(Service, part.service_id)
        name = name_with_option(service.name, part.option_name)
        done = [SaleLine(kind="service", name=name, quantity=1, unit_price=part.price, staff_id=chosen.staff_id, service_id=service.id)]
        done += [SaleLine(kind="extra", name=e.name, quantity=1, unit_price=e.price, staff_id=chosen.staff_id) for e in chosen.extras]
        lines += done
        earning += [(item, service) for item in done]
    lines += [_take_from_stock(item, salon_id, db) for item in payload.products]
    for position, item in enumerate(lines):
        item.position, item.amount = position, item.unit_price * item.quantity
    subtotal = sum(item.amount for item in lines)
    off, reason = None, payload.discount_reason
    if payload.promotion_id or payload.used_package_id:
        off, reason = _offer(payload, booking, db)
    discount = _discount(payload, subtotal) if off is None else sum(off)
    total = subtotal - discount
    paid = sum((p.amount for p in payload.payments), Decimal(0))
    client = _client(payload, booking, salon_id, db)
    if paid < total and payload.rest_later and client is None:
        raise _invalid("Choose which client pays the rest later.")
    if paid > total or (paid < total and not payload.rest_later):
        raise _invalid(f"The payments add up to Rs. {paid:,.2f}, but the total is Rs. {total:,.2f}.")

    sale = Sale(
        salon_id=salon_id, booking_id=payload.booking_id, request_id=payload.request_id,
        customer_name=booking.customer_name if booking else client.name if client else payload.customer_name,
        client_record_id=client.id if client else None, owed=total - paid, written_off=Decimal(0),
        subtotal=subtotal, discount=discount, discount_reason=reason if discount else "", total=total,
        promotion_id=payload.promotion_id, used_package_id=payload.used_package_id, lines=lines,
        payments=[Payment(salon_id=salon_id, kind="payment", method=p.method, amount=p.amount) for p in payload.payments],
    )
    off_each = iter(off or [])
    for item, service in earning:
        taken = None if off is None else next(off_each) if item.kind == "service" else Decimal(0)
        commission.give(sale, item, service, db.get(Staff, item.staff_id) if item.staff_id else None, taken)
    return receipts.save(db, admin, sale)


@router.get("/offers/{booking_id}", response_model=BookingOffers)
def list_booking_offers(booking_id: uuid.UUID, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    """The promotions and packages that can pay for this booking."""
    salon_id = uuid.UUID(admin["salon_id"])
    lock_salon(db, salon_id)  # an old booking may get its client here
    booking = db.query(Booking).filter(Booking.id == booking_id, Booking.salon_id == salon_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    found = offers.for_booking(db, booking)
    db.commit()
    return found


@router.get("/owed", response_model=MoneyOwed)
def list_owed(admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)):
    rows = (
        db.query(Sale, ClientRecord.phone).outerjoin(ClientRecord, ClientRecord.id == Sale.client_record_id)
        .filter(Sale.salon_id == uuid.UUID(admin["salon_id"]), Sale.owed > 0).order_by(Sale.created_at, Sale.number).all()
    )
    age = lambda sale: (localtime.today() - sale.created_at.astimezone(localtime.SALON_TZ).date()).days
    return MoneyOwed(
        total=sum((sale.owed for sale, _ in rows), Decimal(0)),
        sales=[
            OwedSale(client_id=sale.client_record_id, phone=phone or "", days=age(sale), sale=SaleRead.model_validate(sale))
            for sale, phone in rows
        ],
    )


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
        days = period(from_date, to_date)
        sales = sales.filter(days.includes(Sale.created_at))
        money = money.filter(days.includes(Payment.created_at))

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


def _put_back(sale: Sale, db: Session) -> None:
    for item in sale.lines:
        if item.product_id:
            product = db.query(Product).filter(Product.id == item.product_id).populate_existing().one()
            product.stock += item.quantity


@router.post("/{sale_id}/payments", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
def add_payment(
    sale_id: uuid.UUID, payload: LaterPayment, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """Something more of what is owed."""
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    sale = _own_sale(sale_id, admin, db)
    db.refresh(sale)  # another payment may just have been saved
    if payload.request_id is not None and any(p.request_id == payload.request_id for p in sale.payments):
        return sale
    if payload.amount > sale.owed:
        raise _conflict(f"Only Rs. {sale.owed:,.2f} is still owed." if sale.owed else "Nothing is owed on this sale.")
    payment = Payment(salon_id=sale.salon_id, kind="payment", method=payload.method, amount=payload.amount, request_id=payload.request_id)
    cash.put_in_drawer(db, sale.salon_id, [payment])
    sale.payments.append(payment)
    before = sale.owed
    sale.owed = before - payload.amount
    audit.record(db, admin, "sale.payment", f"Receipt {sale.number}", {"owed": [f"{before:.2f}", f"{sale.owed:.2f}"]})
    db.commit()
    return sale


@router.post("/{sale_id}/write-off", response_model=SaleRead)
def write_off(
    sale_id: uuid.UUID, payload: WriteOffRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """For money that will never be paid. What was paid and earned stays."""
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    sale = _own_sale(sale_id, admin, db)
    db.refresh(sale)
    if not sale.owed:
        raise _conflict("Nothing is owed on this sale.")
    audit.record(db, admin, "sale.written_off", f"Receipt {sale.number}", {"owed": [f"{sale.owed:.2f}", "0.00"], "reason": ["", payload.reason]})
    sale.written_off, sale.owed = sale.written_off + sale.owed, Decimal(0)
    db.commit()
    return sale


@router.post("/{sale_id}/cancel", response_model=SaleRead)
def cancel_sale(
    sale_id: uuid.UUID, payload: CancelRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    """Undoes a sale nobody paid for, such as a package visit recorded by mistake."""
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    sale = _own_sale(sale_id, admin, db)
    db.refresh(sale)
    if sale.cancelled:
        raise _conflict("This sale is already undone.")
    if sale.paid > 0:
        raise _conflict("Refund this sale instead.")
    if payload.restock:
        _put_back(sale, db)
    sale.cancelled, sale.owed, sale.undone_at = True, Decimal(0), datetime.now(timezone.utc)
    for item in sale.lines:
        item.commission = Decimal(0)
    audit.record(db, admin, "sale.cancelled", f"Receipt {sale.number}", {"reason": ["", payload.reason]})
    db.commit()
    return sale


@router.post("/{sale_id}/refunds", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
def refund_sale(
    sale_id: uuid.UUID, payload: RefundRequest, admin: dict = Depends(get_current_salon_admin), db: Session = Depends(get_db)
):
    lock_salon(db, uuid.UUID(admin["salon_id"]))
    sale = _own_sale(sale_id, admin, db)
    db.refresh(sale)  # another refund may just have been saved
    left = sale.paid - sale.refunded
    if payload.amount > left:
        raise _conflict(f"Only Rs. {left:,.2f} of this sale can still be refunded.")
    if payload.restock:
        if payload.amount != left:
            raise _conflict("Products only go back into stock with a full refund.")
        _put_back(sale, db)
    before = sale.refunded
    back = commission.taken_back(sale, payload.amount, everything=payload.amount == left)
    tax_back = tax.taken_back(sale, payload.amount, everything=payload.amount == left)
    if payload.amount == left:
        sale.cancelled, sale.owed = True, Decimal(0)
    given_back = Payment(
        salon_id=sale.salon_id, kind="refund", method=payload.method, amount=payload.amount, reason=payload.reason,
        commission=sum((part.amount for part in back), Decimal(0)), commissions=back, tax=tax_back,
    )
    cash.put_in_drawer(db, sale.salon_id, [given_back])
    sale.payments.append(given_back)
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
    email_sent = booking_emails.receipt(db, booking, sale)
    db.commit()
    return ReceiptSent(email_sent=email_sent)
