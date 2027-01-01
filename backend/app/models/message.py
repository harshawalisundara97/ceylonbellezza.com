import uuid
from datetime import datetime

from sqlalchemy import DateTime, func, Index, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Message(Base):
    """An email to send, or one that was. See app/messages.py."""

    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_waiting", "next_try_at", postgresql_where=text("status = 'waiting'")),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(10), default="waiting")  # then "sent" or "failed"
    # Encrypted, with the address. Deleted as soon as the email is sent or given up.
    content: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(default=0)
    next_try_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    give_up_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
