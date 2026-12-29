import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Column, ForeignKey, Numeric, String, Table, false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.service import Service

staff_services = Table(
    "staff_services",
    Base.metadata,
    Column("staff_id", UUID(as_uuid=True), ForeignKey("staff.id"), primary_key=True),
    Column("service_id", UUID(as_uuid=True), ForeignKey("services.id"), primary_key=True),
)


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    bio: Mapped[str] = mapped_column(String(1000), default="")
    # Hidden from clients and not bookable, but kept for past bookings.
    archived: Mapped[bool] = mapped_column(default=False, server_default=false())
    # The services this person performs. They can only be booked for these.
    # Never public, nor shown to stylists.
    commission_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, server_default="0")
    services: Mapped[list["Service"]] = relationship(secondary=staff_services, lazy="selectin")

    @property
    def service_ids(self) -> list[uuid.UUID]:
        return [service.id for service in self.services]


class StaffAvailability(Base):
    __tablename__ = "staff_availability"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staff_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id"), index=True)
    day_of_week: Mapped[int]  # 0=Monday .. 6=Sunday
    start_time: Mapped[str] = mapped_column(String(5))  # "09:00"
    end_time: Mapped[str] = mapped_column(String(5))  # "17:00"


class TimeOff(Base):
    """When someone, or the whole salon, can't be booked: on every day from `first_day` to `last_day`."""

    __tablename__ = "time_off"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), index=True)
    # None for the whole salon.
    staff_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id", ondelete="CASCADE"))
    first_day: Mapped[date]
    last_day: Mapped[date | None]  # None: until it is removed, e.g. a daily lunch break
    start_time: Mapped[str | None] = mapped_column(String(5))  # both None for the whole day
    end_time: Mapped[str | None] = mapped_column(String(5))
    note: Mapped[str] = mapped_column(String(100), default="")  # for the salon only
