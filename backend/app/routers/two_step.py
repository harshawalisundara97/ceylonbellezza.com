"""The second step of an operator's sign-in, and turning it on and off."""

from datetime import timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit, two_step
from app.auth.dependencies import SignedIn, get_operator_session
from app.auth.security import create_access_token, decode_access_token, verify_password
from app.database import get_db
from app.models import PlatformAdmin
from app.rate_limit import enforce_codes
from app.routers.auth import CODE_TOKEN_USE, TokenResponse, token_response

router = APIRouter(prefix="/auth", tags=["auth"])

SETUP_LIFETIME = timedelta(minutes=15)
SETUP_USE = "two-step-setup"
WRONG_CODE = "That code is wrong or was already used. Wait for the next one and try again."
UNREADABLE = "We can't check your app's codes right now. Use a recovery code, or ask whoever runs the server to reset your sign-in."


class CodeRequest(BaseModel):
    code_token: str = Field(max_length=1000)
    code: str = Field(max_length=50)


class StateResponse(BaseModel):
    on: bool
    recovery_codes_left: int


class StartResponse(BaseModel):
    key: str
    address: str
    picture: str
    setup_token: str


class ConfirmRequest(BaseModel):
    setup_token: str = Field(max_length=1000)
    code: str = Field(max_length=50)


class ConfirmResponse(TokenResponse):
    recovery_codes: list[str]


class TurnOffRequest(BaseModel):
    password: str = Field(max_length=1000)
    code: str = Field(max_length=50)


def _locked(db: Session, account_id) -> PlatformAdmin | None:
    """Locked and read again, so the same code sent twice at once works only once."""
    return db.query(PlatformAdmin).filter(PlatformAdmin.id == account_id).populate_existing().with_for_update().first()


def _problem_with(db: Session, admin: PlatformAdmin, code: str) -> str | None:
    """Uses the code up, or says why it can't be used."""
    if two_step.use_recovery_code(admin, code):
        audit.record(db, audit.actor(admin), "account.recovery_code_used")
        return None
    try:
        return None if two_step.use_app_code(admin, code) else WRONG_CODE
    except two_step.KeyUnreadable:
        return UNREADABLE


def _refused(detail: str) -> HTTPException:
    # Not 401: the session itself is fine.
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


@router.post("/platform-admin/code", response_model=TokenResponse)
def second_step(payload: CodeRequest, db: Session = Depends(get_db)):
    again = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="That took too long. Please sign in again.")
    try:
        claims = decode_access_token(payload.code_token)
    except jwt.InvalidTokenError:
        raise again
    if claims.get("use") != CODE_TOKEN_USE:
        raise again
    enforce_codes(db, "sign-in", claims["sub"], claims["sv"])
    admin = _locked(db, claims["sub"])
    if admin is None or admin.session_version != claims["sv"]:
        raise again
    if problem := _problem_with(db, admin, payload.code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=problem)
    db.commit()
    return token_response(admin)


@router.get("/two-step", response_model=StateResponse)
def state(session: SignedIn = Depends(get_operator_session)):
    return StateResponse(on=session.account.two_step_secret is not None, recovery_codes_left=len(session.account.recovery_codes))


def _ensure_off(admin: PlatformAdmin) -> None:
    if admin.two_step_secret is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Two-step sign-in is already on.")


@router.post("/two-step/start", response_model=StartResponse)
def start(session: SignedIn = Depends(get_operator_session)):
    """Saves nothing: the new key travels in `setup_token` until a code shows that the app has it."""
    admin = session.account
    _ensure_off(admin)
    key = two_step.new_key()
    address = two_step.address(key, admin.email)
    claims = {"sub": str(admin.id), "sv": admin.session_version, "use": SETUP_USE, "key": key}
    return StartResponse(
        key=key, address=address, picture=two_step.picture(address), setup_token=create_access_token(claims, lifetime=SETUP_LIFETIME)
    )


@router.post("/two-step/confirm", response_model=ConfirmResponse)
def confirm(payload: ConfirmRequest, session: SignedIn = Depends(get_operator_session), db: Session = Depends(get_db)):
    """Ends every session; the answer holds a new token for this one."""
    enforce_codes(db, "change", session.account.id, session.account.session_version)
    admin = _locked(db, session.account.id)
    _ensure_off(admin)
    started_again = _refused("That took too long. Please start the setup again.")
    try:
        claims = decode_access_token(payload.setup_token)
    except jwt.InvalidTokenError:
        raise started_again
    if (claims.get("use"), claims["sub"], claims.get("sv")) != (SETUP_USE, str(admin.id), admin.session_version):
        raise started_again
    step = two_step.matching_step(claims["key"], payload.code)
    if step is None:
        raise _refused("That code is wrong. Check that the phone's clock is right, and type the newest code.")
    codes = two_step.turn_on(admin, claims["key"], step)
    audit.record(db, audit.actor(admin), "account.two_step_on")
    db.commit()
    return ConfirmResponse(**token_response(admin).model_dump(), recovery_codes=codes)


@router.post("/two-step/off", response_model=TokenResponse)
def turn_off(payload: TurnOffRequest, session: SignedIn = Depends(get_operator_session), db: Session = Depends(get_db)):
    """For a new phone: the console stays closed until it is set up again."""
    enforce_codes(db, "change", session.account.id, session.account.session_version)
    admin = _locked(db, session.account.id)
    if not verify_password(payload.password, admin.password_hash):
        raise _refused("Your password is wrong")
    if problem := _problem_with(db, admin, payload.code):
        raise _refused(problem)
    two_step.turn_off(admin)
    audit.record(db, audit.actor(admin), "account.two_step_off")
    db.commit()
    return token_response(admin)
