import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

client_favourites = Table(
    "client_favourites",
    Base.metadata,
    Column("client_id", UUID(as_uuid=True), ForeignKey("clients.id", ondelete="CASCADE"), primary_key=True),
    Column("salon_id", UUID(as_uuid=True), ForeignKey("salons.id", ondelete="CASCADE"), primary_key=True),
)


class Client(Base):
    """Someone who proved an email address is theirs. Their bookings are the ones made with that address."""

    __tablename__ = "clients"
    __table_args__ = (UniqueConstraint("email", name="uq_clients_email"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255))  # lower case
    # Each sign-in link carries the number it was made at, so using one ends all earlier ones.
    sign_ins: Mapped[int] = mapped_column(default=0, server_default="0")
    session_version: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
