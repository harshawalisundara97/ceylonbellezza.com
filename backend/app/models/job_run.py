from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class JobRun(Base):
    """One row for each kind of scheduled work. See app/job_watch.py."""

    __tablename__ = "job_runs"

    name: Mapped[str] = mapped_column(String(50), primary_key=True)
    watched_since: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_good_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the operator was told it is late. Cleared by the next good run.
    told_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
