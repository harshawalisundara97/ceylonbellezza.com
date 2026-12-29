"""What a stylist earns from a sale: a share of what the client paid for the service and its extras."""

from decimal import ROUND_HALF_UP, Decimal

from app.models import Sale, Service, Staff

CENT = Decimal("0.01")


def give(sale: Sale, service: Service, staff: Staff | None) -> None:
    """Sets the commission of each line. A discount is shared over the lines; products earn none."""
    if staff is None or not sale.subtotal:
        return
    percent = service.commission_percent if service.commission_percent is not None else staff.commission_percent
    for item in sale.lines:
        if item.kind != "product":
            paid = item.amount * sale.total / sale.subtotal
            item.commission = (paid * percent / 100).quantize(CENT, ROUND_HALF_UP)


def taken_back(sale: Sale, amount: Decimal) -> Decimal:
    """The part that goes with this refund. All refunds together never take back more than was given."""
    given = sum((item.commission for item in sale.lines), Decimal(0))
    up_to = lambda refunded: (given * refunded / sale.total).quantize(CENT, ROUND_HALF_UP)
    return up_to(sale.refunded + amount) - up_to(sale.refunded)
