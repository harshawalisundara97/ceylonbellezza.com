import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, false, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Sale(Base):
    """What a client was charged. Never changed afterwards: mistakes are refunded and recorded again."""

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("salon_id", "number", name="uq_sales_number"),
        UniqueConstraint("salon_id", "request_id", name="uq_sales_request"),
        CheckConstraint("discount >= 0 AND discount <= subtotal AND total = subtotal - discount", name="ck_sales_balance"),
        CheckConstraint("owed >= 0 AND written_off >= 0 AND owed + written_off <= total", name="ck_sales_owed"),
        CheckConstraint("tax_rate >= 0 AND tax >= 0 AND tax <= total", name="ck_sales_tax"),
        Index("ix_sales_salon_created", "salon_id", "created_at"),
        Index("ix_sales_owed", "salon_id", "created_at", postgresql_where=text("owed > 0")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="SET NULL"), index=True
    )
    number: Mapped[int]  # the receipt number, counted for each salon
    request_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # chosen by the browser, so sending twice sells once
    customer_name: Mapped[str] = mapped_column(String(150))  # empty for someone who walked in
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    discount_reason: Mapped[str] = mapped_column(String(100), default="")
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    # Still to be paid, by a known client. Money given back is not owed again.
    owed: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    written_off: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")  # was owed, and won't be paid
    # Copied from the salon's settings when sold. See app/tax.py. The tax is part of the total, before refunds.
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, server_default="0")
    tax_number: Mapped[str] = mapped_column(String(30), default="", server_default="")
    tax: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    client_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("client_records.id", ondelete="SET NULL", name="fk_sales_client_record_id"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    # Everything paid was given back, or undone when nothing was paid. Then the booking can be paid again and what it used is free again.
    cancelled: Mapped[bool] = mapped_column(default=False, server_default=false())
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # only for a sale nobody paid for
    promotion_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("promotions.id", ondelete="SET NULL", name="fk_sales_promotion_id"), index=True
    )
    used_package_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("client_packages.id", ondelete="SET NULL", name="fk_sales_used_package_id"), index=True
    )
    sold_package_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("client_packages.id", ondelete="SET NULL", name="fk_sales_sold_package_id"), index=True
    )

    lines: Mapped[list["SaleLine"]] = relationship(order_by="SaleLine.position", lazy="selectin")
    payments: Mapped[list["Payment"]] = relationship(order_by="Payment.created_at", lazy="selectin")

    @property
    def paid(self) -> Decimal:
        """Before refunds."""
        return sum((p.amount for p in self.payments if p.kind == "payment"), Decimal(0))

    @property
    def refunded(self) -> Decimal:
        return sum((p.amount for p in self.payments if p.kind == "refund"), Decimal(0))

    @property
    def tax_back(self) -> Decimal:
        """The part of the tax that no longer counts."""
        return self.tax if self.undone_at else sum((p.tax for p in self.payments if p.kind == "refund"), Decimal(0))


class SaleLine(Base):
    __tablename__ = "sale_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0 AND unit_price >= 0 AND amount = quantity * unit_price", name="ck_sale_lines_amount"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sale_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sales.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(20))  # service, extra, product or package
    name: Mapped[str] = mapped_column(String(255))  # copied, so renaming a service leaves receipts alone
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    staff_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id", ondelete="SET NULL"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL", name="fk_sale_lines_product_id")
    )
    # Only for what was sold without a booking: otherwise the booking says it.
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL", name="fk_sale_lines_service_id")
    )
    # Worked out when sold, so a new rate changes nothing in the past.
    commission: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")


class Payment(Base):
    """Money in, or back out again as a refund. The amount is always positive."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0 AND kind IN ('payment', 'refund')", name="ck_payments_amount"),
        UniqueConstraint("sale_id", "request_id", name="uq_payments_request"),
        Index("ix_payments_salon_created", "salon_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    sale_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sales.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    method: Mapped[str] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reason: Mapped[str] = mapped_column(String(200), default="")
    request_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))  # as for a sale, for payments added later
    # The drawer that cash went into or came out of. Empty when none was open.
    drawer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cash_drawers.id", ondelete="SET NULL", name="fk_payments_drawer_id"), index=True
    )
    # For a refund: the commission taken back with it, from everyone together.
    commission: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    # For a refund: the tax in it.
    tax: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    commissions: Mapped[list["RefundCommission"]] = relationship()


class RefundCommission(Base):
    """What one stylist gave back with a refund."""

    __tablename__ = "refund_commissions"

    payment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("payments.id", ondelete="CASCADE"), primary_key=True)
    staff_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id", ondelete="CASCADE"), primary_key=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
