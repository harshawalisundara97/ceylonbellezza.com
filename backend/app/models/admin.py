import uuid

from sqlalchemy import JSON, BigInteger, ForeignKey, String, false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.security import hash_password
from app.database import Base


class _Account:
    """What both kinds of sign-in share."""

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # Every token carries this number. Raising it ends all sessions and unused reset links.
    session_version: Mapped[int] = mapped_column(default=1, server_default="1")
    # Set for passwords someone else chose. Until it is changed, nothing else is allowed.
    must_change_password: Mapped[bool] = mapped_column(default=False, server_default=false())

    def set_password(self, password: str) -> None:
        self.password_hash = hash_password(password)
        self.must_change_password = False
        self.end_sessions()

    def end_sessions(self) -> None:
        self.session_version += 1


class PlatformAdmin(_Account, Base):
    __tablename__ = "platform_admins"

    # Two-step sign-in: see app/two_step.py. No secret means it is not set up yet.
    two_step_secret: Mapped[str | None] = mapped_column(String(255))
    two_step_used: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")  # time step of the last code
    recovery_codes: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")


class SalonAdmin(_Account, Base):
    __tablename__ = "salon_admins"

    salon_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("salons.id"))
    # "owner", "manager" or "stylist". What each may do is in app/auth/dependencies.py.
    role: Mapped[str] = mapped_column(String(20), default="owner", server_default="owner")
    # Whose bookings a stylist sees. None for owners and managers.
    staff_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("staff.id", ondelete="CASCADE"))
