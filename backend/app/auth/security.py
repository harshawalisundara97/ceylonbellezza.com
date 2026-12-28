from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


def _password_bytes(password: str) -> bytes:
    # bcrypt only uses the first 72 bytes and raises an error for more. Cutting
    # here keeps longer passwords that were saved earlier working.
    return password.encode()[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(password), password_hash.encode())
    except ValueError:  # the stored value is not a bcrypt hash
        return False


def create_access_token(data: dict, lifetime: timedelta | None = None, not_after: datetime | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (lifetime or timedelta(minutes=settings.access_token_expire_minutes))
    to_encode["exp"] = min(expire, not_after) if not_after else expire
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Return the claims, or raise jwt.InvalidTokenError."""
    return jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub"]},
    )
