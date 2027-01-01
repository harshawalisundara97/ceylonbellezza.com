import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Salon(Base):
    __tablename__ = "salons"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20))  # "mens" | "womens" | "unisex"
    address: Mapped[str] = mapped_column(String(300))
    city: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(30), default="", server_default="")
    latitude: Mapped[float | None] = mapped_column(nullable=True)
    longitude: Mapped[float | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # "active" | "suspended"
    enabled_modules: Mapped[dict] = mapped_column(JSON, default=lambda: {"gallery": True, "booking": True, "contact_form": True})
    template_settings: Mapped[dict] = mapped_column(JSON, default=dict)
    # What clients can do online. See app/booking_rules.py.
    booking_notice_hours: Mapped[int] = mapped_column(default=0, server_default="0")
    booking_days_ahead: Mapped[int] = mapped_column(default=90, server_default="90")
    change_notice_hours: Mapped[int] = mapped_column(default=0, server_default="0")
    confirms_automatically: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    def has_module(self, name: str) -> bool:
        """Whether the operator has left this feature on. Features are on unless switched off."""
        return (self.enabled_modules or {}).get(name, True)


class SalonHours(Base):
    __tablename__ = "salon_hours"
    __table_args__ = (UniqueConstraint("salon_id", "day_of_week", name="uq_salon_hours_day"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    day_of_week: Mapped[int]  # 0=Monday .. 6=Sunday, in Sri Lankan time
    start_time: Mapped[str] = mapped_column(String(5))  # "09:00"
    end_time: Mapped[str] = mapped_column(String(5))
