"""What a stylist earns from a sale: a share of what the client paid for the service and its extras."""

from decimal import ROUND_HALF_UP, Decimal

from app.models import Sale, Service, Staff

CENT = Decimal("0.01")


def give(sale: Sale, service: Service, staff: Staff | None, off_service: Decimal | None = None) -> None:
    """Sets the commission of each line; products earn none. A discount is shared over the lines, unless it is
    `off_service`: a promotion or package only takes it off the service. So a visit paid with a package earns nothing."""
    if staff is None or not sale.subtotal:
        return
    percent = service.commission_percent if service.commission_percent is not None else staff.commission_percent
    for item in sale.lines:
        if item.kind != "product":
            if off_service is None:
                paid = item.amount * sale.total / sale.subtotal
            else:
                paid = item.amount - (off_service if item.kind == "service" else 0)
            item.commission = (paid * percent / 100).quantize(CENT, ROUND_HALF_UP)


def taken_back(sale: Sale, amount: Decimal) -> Decimal:
    """The part that goes with this refund. All refunds together never take back more than was given."""
    given = sum((item.commission for item in sale.lines), Decimal(0))
    up_to = lambda refunded: (given * refunded / sale.total).quantize(CENT, ROUND_HALF_UP)
    return up_to(sale.refunded + amount) - up_to(sale.refunded)
