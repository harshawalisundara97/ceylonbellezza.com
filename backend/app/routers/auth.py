from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import SUSPENDED
from app.auth.security import create_access_token, verify_password
from app.database import get_db
from app.models import PlatformAdmin, Salon, SalonAdmin
from app.rate_limit import LOGIN_PER_ACCOUNT, LOGIN_PER_ADDRESS, client_address, enforce

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=1000)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


def _limit_attempts(request: Request, role: str, email: str, db: Session) -> None:
    address = client_address(request)
    message = "Too many sign-in attempts. Please wait 15 minutes and try again."
    enforce(db, LOGIN_PER_ADDRESS, address, message=message)
    enforce(db, LOGIN_PER_ACCOUNT, address, role, email.strip().lower(), message=message)


@router.post("/salon-admin/login", response_model=TokenResponse)
def salon_admin_login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _limit_attempts(request, "salon", payload.email, db)
    admin = db.query(SalonAdmin).filter(SalonAdmin.email == payload.email).first()
    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if db.get(Salon, admin.salon_id).status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SUSPENDED)
    token = create_access_token({"sub": str(admin.id), "role": "salon_admin", "salon_id": str(admin.salon_id)})
    return TokenResponse(access_token=token)


@router.post("/platform-admin/login", response_model=TokenResponse)
def platform_admin_login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _limit_attempts(request, "platform", payload.email, db)
    admin = db.query(PlatformAdmin).filter(PlatformAdmin.email == payload.email).first()
    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token({"sub": str(admin.id), "role": "platform_admin"})
    return TokenResponse(access_token=token)
