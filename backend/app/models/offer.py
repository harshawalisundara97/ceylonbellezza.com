import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Promotion(Base):
    """Less to pay for visits on some days. Its terms never change: end it and make another."""

    __tablename__ = "promotions"
    __table_args__ = (
        CheckConstraint("(percent IS NULL) <> (amount IS NULL)", name="ck_promotions_kind"),
        CheckConstraint("first_day <= last_day", name="ck_promotions_days"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    percent: Mapped[int | None]
    amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    service_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("services.id"))  # None: every service
    first_day: Mapped[date]
    last_day: Mapped[date]
    use_limit: Mapped[int | None]  # for all clients together
    once_per_client: Mapped[bool] = mapped_column(default=False)
    archived: Mapped[bool] = mapped_column(default=False)


class Package(Base):
    """Several visits for one service, paid at once. What was sold keeps its own terms, in ClientPackage."""

    __tablename__ = "packages"
    __table_args__ = (CheckConstraint("visits > 0 AND price > 0 AND valid_days > 0", name="ck_packages_terms"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("services.id"))
    visits: Mapped[int]
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    valid_days: Mapped[int]
    archived: Mapped[bool] = mapped_column(default=False)


class ClientPackage(Base):
    """A package someone bought. The sales that used it are counted, so what is left can't drift."""

    __tablename__ = "client_packages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    client_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("client_records.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("services.id"))
    visits: Mapped[int]
    last_day: Mapped[date]
