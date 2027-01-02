import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Service(Base):
    __tablename__ = "services"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(String(1000), default="")
    category: Mapped[str] = mapped_column(String(100))
    # With options, the lowest price and the shortest length among them, so searches and "from" prices need not look further.
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    duration_minutes: Mapped[int]
    # Hidden from clients and not bookable, but kept for past bookings.
    archived: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Used instead of the stylist's own rate. Never public, nor shown to stylists.
    commission_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))

    options: Mapped[list["ServiceOption"]] = relationship(order_by="ServiceOption.position", cascade="all, delete-orphan", passive_deletes=True)

    @property
    def has_options(self) -> bool:
        return bool(self.options)


class ServiceOption(Base):
    """One way to have a service, such as "Long hair". Bookings copy what they need, so an option can change or go."""

    __tablename__ = "service_options"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    name: Mapped[str] = mapped_column(String(60))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    duration_minutes: Mapped[int]


def name_with_option(service: str, option: str | None) -> str:
    """As it is called in bookings, emails and receipts."""
    return f"{service} ({option})" if option else service
