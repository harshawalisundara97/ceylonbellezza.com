"""What a stylist earns from a sale: a share of the price, after discounts, of the service and its extras.

It is earned in full on the day of the sale, also when the client still owes part of it, and a debt written off later
changes nothing: the work was done. A refund takes back its share of the price. When everything paid was given back, or
a sale nobody paid for is undone, nothing is earned."""

import uuid
from decimal import ROUND_HALF_UP, Decimal

from app.models import RefundCommission, Sale, SaleLine, Service, Staff

CENT = Decimal("0.01")


def give(sale: Sale, item: SaleLine, service: Service, staff: Staff | None, off_service: Decimal | None = None) -> None:
    """Sets the commission of one line, a service or its extra; products earn none. A discount is shared over the
    lines, unless it is `off_service`: a promotion or package only takes it off the service. So a visit paid with a
    package earns nothing."""
    if staff is None or not sale.subtotal:
        return
    percent = service.commission_percent if service.commission_percent is not None else staff.commission_percent
    if off_service is None:
        paid = item.amount * sale.total / sale.subtotal
    else:
        paid = item.amount - (off_service if item.kind == "service" else 0)
    item.commission = (paid * percent / 100).quantize(CENT, ROUND_HALF_UP)


def taken_back(sale: Sale, amount: Decimal, everything: bool) -> list[RefundCommission]:
    """Each stylist's part that goes with this refund, or all that is left of it with the last one."""
    given: dict[uuid.UUID, Decimal] = {}
    for item in sale.lines:
        if item.staff_id is not None and item.commission:
            given[item.staff_id] = given.get(item.staff_id, Decimal(0)) + item.commission
    up_to = lambda whole, refunded: (whole * refunded / sale.total).quantize(CENT, ROUND_HALF_UP)
    parts = {who: (whole if everything else up_to(whole, sale.refunded + amount)) - up_to(whole, sale.refunded) for who, whole in given.items()}
    return [RefundCommission(staff_id=who, amount=part) for who, part in parts.items() if part]
