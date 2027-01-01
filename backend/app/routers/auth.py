import time
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit, invitations
from app.auth.dependencies import ACCOUNTS, SESSION_LIMIT, SignedIn, ensure_usable, session_token, signed_in
from app.auth.security import create_access_token, decode_access_token, verify_password
from app.database import get_db
from app.account_emails import send_password_reset
from app.models import PlatformAdmin, SalonAdmin
from app.rate_limit import (
    LOGIN_PER_ACCOUNT,
    LOGIN_PER_ADDRESS,
    RESET_PER_ACCOUNT,
    RESET_PER_ADDRESS,
    client_address,
    enforce,
)
from app.schemas.fields import NewPassword

router = APIRouter(prefix="/auth", tags=["auth"])

RESET_LINK_LIFETIME = timedelta(hours=1)
CODE_TOKEN_LIFETIME = timedelta(minutes=5)
CODE_TOKEN_USE = "second-step"
# Sending an email takes time, which would show whether the account exists.
FORGOT_MIN_SECONDS = 1.5

AccountKind = Literal["salon", "platform"]
_ROLES = {"salon": "salon_admin", "platform": "platform_admin"}


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=1000)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    must_change_password: bool = False
    must_set_up_two_step: bool = False


class OperatorSignIn(TokenResponse):
    """Either a session, or a `code_token` to send with a code to /auth/platform-admin/code."""

    access_token: str | None = None
    code_token: str | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(max_length=1000)
    new_password: NewPassword


class ForgotPasswordRequest(BaseModel):
    account: AccountKind
    email: str = Field(max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(max_length=1000)
    new_password: NewPassword


class ResetPasswordResponse(BaseModel):
    account: AccountKind


def _find(db: Session, model: type[PlatformAdmin] | type[SalonAdmin], email: str):
    """Capital letters don't matter: phones like to add them. An exact match wins if there are two."""
    typed = email.strip()
    return (
        db.query(model)
        .filter(func.lower(model.email) == typed.lower())
        .order_by((model.email == typed).desc())
        .first()
    )


def _limit_attempts(request: Request, role: str, email: str, db: Session) -> None:
    address = client_address(request)
    message = "Too many sign-in attempts. Please wait 15 minutes and try again."
    enforce(db, LOGIN_PER_ADDRESS, address, message=message)
    enforce(db, LOGIN_PER_ACCOUNT, address, role, email.strip().lower(), message=message)


def token_response(account: PlatformAdmin | SalonAdmin, since: datetime | None = None) -> TokenResponse:
    return TokenResponse(
        access_token=session_token(account, since),
        must_change_password=account.must_change_password,
        must_set_up_two_step=isinstance(account, PlatformAdmin) and account.two_step_secret is None,
    )


@router.post("/salon-admin/login", response_model=TokenResponse)
def salon_admin_login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _limit_attempts(request, "salon", payload.email, db)
    admin = _find(db, SalonAdmin, payload.email)
    if not verify_password(payload.password, admin and admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    ensure_usable(admin, db)
    return token_response(admin)


@router.post("/platform-admin/login", response_model=OperatorSignIn)
def platform_admin_login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _limit_attempts(request, "platform", payload.email, db)
    admin = _find(db, PlatformAdmin, payload.email)
    if not verify_password(payload.password, admin and admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if admin.two_step_secret is None:
        return OperatorSignIn(**token_response(admin).model_dump())
    # No role, so it is not a session.
    claims = {"sub": str(admin.id), "sv": admin.session_version, "use": CODE_TOKEN_USE}
    return OperatorSignIn(code_token=create_access_token(claims, lifetime=CODE_TOKEN_LIFETIME))


@router.post("/refresh", response_model=TokenResponse)
def refresh(session: SignedIn = Depends(signed_in)):
    """A fresh token for someone still working, up to SESSION_LIMIT after they signed in."""
    if datetime.now(timezone.utc) >= session.since + SESSION_LIMIT:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in again.")
    return token_response(session.account, session.since)


@router.post("/password", response_model=TokenResponse)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    session: SignedIn = Depends(signed_in),
    db: Session = Depends(get_db),
):
    """Ends every other session; the answer holds a new token for this one."""
    enforce(
        db, LOGIN_PER_ACCOUNT, "change-password", str(session.account.id),
        message="Too many attempts. Please wait 15 minutes and try again.",
    )
    if not verify_password(payload.current_password, session.account.password_hash):
        # Not 401: the session itself is fine.
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Your current password is wrong")
    if payload.new_password == payload.current_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a password you haven't been using"
        )
    session.account.set_password(payload.new_password)
    audit.record(db, audit.actor(session.account), "account.password_changed")
    db.commit()
    return token_response(session.account)


@router.post("/end-sessions", status_code=status.HTTP_204_NO_CONTENT)
def end_sessions(session: SignedIn = Depends(signed_in), db: Session = Depends(get_db)):
    """Signs this account out on every device, this one included."""
    session.account.end_sessions()
    audit.record(db, audit.actor(session.account), "account.signed_out_everywhere")
    db.commit()


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Always gives the same answer, so nobody can use it to find out who has an account."""
    started = time.monotonic()
    message = "Too many requests. Please wait an hour and try again."
    enforce(db, RESET_PER_ADDRESS, client_address(request), message=message)
    enforce(db, RESET_PER_ACCOUNT, payload.account, payload.email.strip().lower(), message=message)

    admin = _find(db, ACCOUNTS[_ROLES[payload.account]], payload.email)
    if admin is not None:
        # "use" keeps this apart from session tokens, which have a role instead.
        token = create_access_token(
            {"sub": str(admin.id), "sv": admin.session_version, "use": "reset-password", "account": payload.account},
            lifetime=RESET_LINK_LIFETIME,
        )
        send_password_reset(db, admin.email, token)
        db.commit()
    time.sleep(max(0.0, FORGOT_MIN_SECONDS - (time.monotonic() - started)))
    return {"detail": "If that email has an account, we've sent it a link."}


@router.post("/reset-password", response_model=ResetPasswordResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """For invitations too. The link stops working once used, because a new password raises the session version."""
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="This link has expired or was already used. Please ask for a new one."
    )
    try:
        claims = decode_access_token(payload.token)
    except jwt.InvalidTokenError:
        raise invalid
    invited = claims.get("use") == invitations.USE
    if not invited and claims.get("use") != "reset-password":
        raise invalid
    model = ACCOUNTS[_ROLES[claims["account"]]]
    # Locked, so the same link used twice at once works only once.
    admin = db.query(model).filter(model.id == claims["sub"]).with_for_update().first()
    if admin is None or admin.session_version != claims["sv"]:
        raise invalid
    admin.set_password(payload.new_password)
    audit.record(db, audit.actor(admin), "account.invitation_accepted" if invited else "account.password_reset")
    db.commit()
    return ResetPasswordResponse(account=claims["account"])
