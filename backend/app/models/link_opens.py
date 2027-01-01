import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class LinkOpens(Base):
    """How often a salon's links were opened each day. Nothing about who opened them."""

    __tablename__ = "link_opens"

    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)  # in Sri Lanka
    source: Mapped[str] = mapped_column(String(20), primary_key=True)
    count: Mapped[int]
