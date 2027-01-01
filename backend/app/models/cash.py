import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class CashDrawer(Base):
    """From opening the drawer to counting it. Cash payments name the drawer they went into, so a closed one never changes."""

    __tablename__ = "cash_drawers"
    __table_args__ = (
        CheckConstraint("opening >= 0 AND counted >= 0", name="ck_cash_drawers_amounts"),
        CheckConstraint("(closed_at IS NULL) = (counted IS NULL) AND (closed_at IS NULL) = (expected IS NULL)", name="ck_cash_drawers_closed"),
        Index("uq_cash_drawers_open", "salon_id", unique=True, postgresql_where=text("closed_at IS NULL")),
        Index("ix_cash_drawers_salon_opened", "salon_id", "opened_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    opening: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # worked out when closed
    counted: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    reason: Mapped[str] = mapped_column(String(200), default="")  # for a difference

    moves: Mapped[list["CashMove"]] = relationship(order_by="CashMove.created_at", lazy="selectin")


class CashMove(Base):
    """Money put in or taken out without a sale. Never changed: a mistake is put right with another one."""

    __tablename__ = "cash_moves"
    __table_args__ = (CheckConstraint("amount > 0 AND kind IN ('in', 'out')", name="ck_cash_moves_amount"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    drawer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cash_drawers.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(3))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    reason: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
