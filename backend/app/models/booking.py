import secrets
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# No 0, 1, I, L, O or U: references are read out over the phone.
REFERENCE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_reference() -> str:
    return "CB-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))

# The last nine digits, however the number was written. Matches app/booking_limits.py.
PHONE_DIGITS = "right(regexp_replace(customer_phone, '[^0-9]', '', 'g'), 9)"
# Online bookings the salon hasn't looked at: waiting for an answer, or confirmed without one.
UNSEEN = "(status = 'pending' OR (status = 'confirmed' AND confirmed_automatically))"


class Booking(Base):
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

    @property
    def duration_minutes(self) -> int:
        return round((self.ends_at - self.scheduled_at).total_seconds() / 60)
