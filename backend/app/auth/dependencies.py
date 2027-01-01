import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app import audit
from app.auth.security import create_access_token, decode_access_token
from app.database import get_db
from app.models import PlatformAdmin, Salon, SalonAdmin, Staff

SUSPENDED = "This salon is suspended. Please contact Ceylon Bellezza."
SWITCHED_OFF = "This sign-in is switched off. Please ask the salon's owner."

# However active someone is, they enter their password again after this long.
SESSION_LIMIT = timedelta(hours=12)

ACCOUNTS = {"platform_admin": PlatformAdmin, "salon_admin": SalonAdmin}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/salon-admin/login", auto_error=False)


@dataclass
class SignedIn:
    account: PlatformAdmin | SalonAdmin
    role: str
    since: datetime  # when the password was entered


def session_token(account: PlatformAdmin | SalonAdmin, since: datetime | None = None) -> str:
    since = since or datetime.now(timezone.utc)
    claims = {"sub": str(account.id), "sv": account.session_version, "since": int(since.timestamp())}
    if isinstance(account, SalonAdmin):
        claims |= {"role": "salon_admin", "salon_id": str(account.salon_id)}
    else:
        claims["role"] = "platform_admin"
    return create_access_token(claims, not_after=since + SESSION_LIMIT)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def ensure_usable(account: PlatformAdmin | SalonAdmin, db: Session) -> None:
    if not isinstance(account, SalonAdmin):
        return
    if db.query(Salon.status).filter(Salon.id == account.salon_id).scalar() != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SUSPENDED)
    if account.role == "stylist":
        # Someone archived no longer works there.
        archived = db.query(Staff.archived).filter(Staff.id == account.staff_id).scalar() if account.staff_id else None
        if archived is not False:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SWITCHED_OFF)


def signed_in(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> SignedIn:
    """Any signed-in account, including one that still has to change its password."""
    if token is None:
        raise _unauthorized("Not authenticated")
    try:
        claims = decode_access_token(token)
        role, account_id = claims["role"], uuid.UUID(claims["sub"])
        model, version, since = ACCOUNTS[role], claims["sv"], claims["since"]
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise _unauthorized("Invalid or expired token")

    # Checked on every request, so an ended session or a suspension takes effect at once.
    account = db.get(model, account_id)
    if account is None or account.session_version != version:
        raise _unauthorized("Your session has ended. Please sign in again.")
    ensure_usable(account, db)
    return SignedIn(account, role, datetime.fromtimestamp(since, timezone.utc))


def _with_role(session: SignedIn, role: str, detail: str) -> None:
    if session.role != role:
        raise _unauthorized(detail)
    if session.account.must_change_password:
        # 428 tells the console to open the account page.
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED, detail="Please choose your own password first."
        )


def get_operator_session(session: SignedIn = Depends(signed_in)) -> SignedIn:
    """Only for setting up two-step sign-in. Everything else needs `get_current_platform_admin`."""
    _with_role(session, "platform_admin", "Platform admin access required")
    return session


def get_current_platform_admin(session: SignedIn = Depends(get_operator_session)) -> dict:
    if session.account.two_step_secret is None:
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED, detail="Please set up two-step sign-in first."
        )
    return audit.actor(session.account)


def get_salon_member(session: SignedIn = Depends(signed_in)) -> dict:
    """Anyone who works at the salon. Stylists must only be given their own bookings: see `only_own_bookings`."""
    _with_role(session, "salon_admin", "Salon admin access required")
    return audit.actor(session.account)


def get_current_salon_admin(admin: dict = Depends(get_salon_member)) -> dict:
    """Owners and managers. The one to use unless there is a reason for another."""
    if admin["salon_role"] not in ("owner", "manager"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owners and managers can do this.")
    return admin


def get_salon_owner(admin: dict = Depends(get_salon_member)) -> dict:
    if admin["salon_role"] != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owners can do this.")
    return admin


def only_own_bookings(admin: dict) -> uuid.UUID | None:
    """The team member whose bookings this account is limited to, or None for all of the salon's."""
    return uuid.UUID(admin["staff_id"]) if admin["salon_role"] == "stylist" else None
