import secrets
import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.database import Base
from app.models.service import name_with_option

if TYPE_CHECKING:
    from app.models.service import Service
    from app.models.staff import Staff

# No 0, 1, I, L, O or U: references are read out over the phone.
REFERENCE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_reference() -> str:
    return "CB-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


def _minutes(start: datetime, end: datetime) -> int:
    return round((end - start).total_seconds() / 60)


# The last nine digits, however the number was written. Matches app/booking_limits.py.
PHONE_DIGITS = "right(regexp_replace(customer_phone, '[^0-9]', '', 'g'), 9)"
# Online bookings the salon hasn't looked at: waiting for an answer, or confirmed without one.
UNSEEN = "(status = 'pending' OR (status = 'confirmed' AND confirmed_automatically))"


class Booking(Base):
    """A visit: one or more services after each other. `services` says who does what and when.

    The service and stylist here are those of the first one; the end and the price are of the whole visit. Only
    `place` in app/booking_rules.py changes them, so they always agree with `services`."""

    __tablename__ = "bookings"
    # Overlaps are checked in app/booking_rules.py; this is a backstop for identical times.
    __table_args__ = (
        Index(
            "uq_booking_active_staff_slot",
            "staff_id",
            "scheduled_at",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
        Index("ix_bookings_salon_scheduled", "salon_id", "scheduled_at"),  # calendars, free times and reports
        Index("ix_bookings_client_email", text("lower(customer_email)")),
        Index("ix_bookings_unseen_phone", text(PHONE_DIGITS), postgresql_where=text(UNSEEN)),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("services.id"))
    staff_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id"), nullable=True)
    customer_name: Mapped[str] = mapped_column(String(150))
    customer_phone: Mapped[str] = mapped_column(String(30))
    customer_email: Mapped[str] = mapped_column(String(255))
    gender: Mapped[str] = mapped_column(String(20))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Copied from the service when booked, so later price changes don't rewrite history.
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # For people to quote. It is not a secret and must never grant access on its own.
    reference: Mapped[str] = mapped_column(String(20), unique=True, index=True, default=new_reference)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    confirmed_automatically: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    # When the client last chose this time online. None for what the salon entered itself.
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # The time a reminder was sent for, so a moved visit gets a new one.
    reminded_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    client_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("client_records.id", ondelete="SET NULL", name="fk_bookings_client_record_id"), index=True
    )

    services: Mapped[list["BookingService"]] = relationship(
        order_by="BookingService.position", cascade="all, delete-orphan", passive_deletes=True
    )

    def __init__(self, **values):
        """Given a service, it is a visit with only that one."""
        super().__init__(**values)
        if self.service_id is not None and not self.services:
            self.services = [
                BookingService(
                    salon_id=self.salon_id, position=0, service_id=self.service_id, staff_id=self.staff_id,
                    starts_at=self.scheduled_at, ends_at=self.ends_at, price=self.price,
                )
            ]

    @classmethod
    def done_by(cls, staff_id: uuid.UUID):
        """For queries: visits in which this stylist does something."""
        return cls.services.any(BookingService.staff_id == staff_id)

    @property
    def duration_minutes(self) -> int:
        return _minutes(self.scheduled_at, self.ends_at)

    @property
    def service_name(self) -> str:
        """Of every service, in order."""
        return ", ".join(part.service_name for part in self.services)

    @property
    def staff_name(self) -> str | None:
        """Everyone who does something, once each. None for anyone."""
        return ", ".join(dict.fromkeys(part.staff_name for part in self.services if part.staff_name)) or None


class BookingService(Base):
    """One service of a visit, with what was agreed when it was booked."""

    __tablename__ = "booking_services"
    __table_args__ = (
        UniqueConstraint("booking_id", "position", name="uq_booking_services_position"),
        Index("ix_booking_services_salon_starts", "salon_id", "starts_at"),  # who is busy when
        Index("ix_booking_services_staff", "staff_id", "starts_at"),
        Index("ix_booking_services_service", "service_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    booking_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("bookings.id", ondelete="CASCADE"))
    position: Mapped[int]
    service_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("services.id"))
    staff_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    option_name: Mapped[str | None] = mapped_column(String(60))  # as it was called then. None for a service without options

    service: Mapped["Service"] = relationship(viewonly=True)
    staff: Mapped["Staff | None"] = relationship(viewonly=True)

    @property
    def service_name(self) -> str:
        return name_with_option(self.service.name, self.option_name)

    @property
    def staff_name(self) -> str | None:
        return self.staff.name if self.staff else None

    @property
    def duration_minutes(self) -> int:
        return _minutes(self.starts_at, self.ends_at)


def with_services():
    """For queries that read many bookings with the names of their services and stylists."""
    return (
        selectinload(Booking.services).joinedload(BookingService.service),
        selectinload(Booking.services).joinedload(BookingService.staff),
    )
