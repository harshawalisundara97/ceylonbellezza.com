import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, decode_access_token
from app.database import get_db
from app.models import PlatformAdmin, Salon, SalonAdmin

SUSPENDED = "This salon is suspended. Please contact Ceylon Bellezza."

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
    if role == "salon_admin" and db.query(Salon.status).filter(Salon.id == account.salon_id).scalar() != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SUSPENDED)
    return SignedIn(account, role, datetime.fromtimestamp(since, timezone.utc))


def _with_role(session: SignedIn, role: str, detail: str) -> None:
    if session.role != role:
        raise _unauthorized(detail)
    if session.account.must_change_password:
        # 428 tells the console to open the change-password page.
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED, detail="Please choose your own password first."
        )


def get_current_platform_admin(session: SignedIn = Depends(signed_in)) -> dict:
    _with_role(session, "platform_admin", "Platform admin access required")
    return {"id": str(session.account.id)}


def get_current_salon_admin(session: SignedIn = Depends(signed_in)) -> dict:
    _with_role(session, "salon_admin", "Salon admin access required")
    return {"id": str(session.account.id), "salon_id": str(session.account.salon_id)}
