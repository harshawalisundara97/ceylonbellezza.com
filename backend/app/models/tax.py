import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TaxSetting(Base):
    """The tax in a salon's prices from a day on, until a later entry. No entry, or a rate of 0, is no tax."""

    __tablename__ = "tax_settings"
    __table_args__ = (
        UniqueConstraint("salon_id", "starts_on", name="uq_tax_settings_day"),
        CheckConstraint("rate >= 0 AND rate <= 100 AND (rate = 0 OR registration_number <> '')", name="ck_tax_settings_rate"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    starts_on: Mapped[date]  # in Sri Lanka
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # percent
    registration_number: Mapped[str] = mapped_column(String(30))
