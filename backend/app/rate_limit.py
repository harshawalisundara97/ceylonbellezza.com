"""Limits how often one visitor can do something.

The counters live in the database because the API runs as many short-lived
instances that share no memory. Addresses and emails are stored only as keyed
hashes.
"""

import hashlib
import hmac
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.models import RateLimit


@dataclass(frozen=True)
class Limit:
    name: str
    requests: int
    per: timedelta


# Many phones in Sri Lanka share one address, so limits per address stay generous.
LOGIN_PER_ACCOUNT = Limit("login-account", 10, timedelta(minutes=15))  # one address trying one account
LOGIN_PER_ADDRESS = Limit("login-address", 60, timedelta(minutes=15))
SECOND_STEP = Limit("second-step", 10, timedelta(minutes=15))
SECOND_STEP_PER_DAY = Limit("second-step-day", 30, timedelta(days=1))  # a guess is right 3 times in a million
RESET_PER_ACCOUNT = Limit("reset-account", 5, timedelta(hours=1))
RESET_PER_ADDRESS = Limit("reset-address", 20, timedelta(hours=1))
CLIENT_LINK_PER_EMAIL = Limit("client-link-email", 5, timedelta(hours=1))
CLIENT_LINK_PER_ADDRESS = Limit("client-link-address", 20, timedelta(hours=1))
INVITATION = Limit("invitation", 20, timedelta(hours=1))  # emails one salon can send to any address
BOOKING = Limit("booking", 20, timedelta(hours=1))
PARTNER_FORM = Limit("partner-form", 10, timedelta(hours=1))
SEARCH_BY_DAY = Limit("search-by-day", 120, timedelta(minutes=10))  # looks through many calendars
LINK_OPENED = Limit("link-opened", 30, timedelta(hours=1))  # so nobody runs up a salon's count
CHAT = Limit("chat", 10, timedelta(minutes=1))
CHAT_PER_ADDRESS = Limit("chat-address", 100, timedelta(days=1))  # so one visitor can't use up the site's day


def client_address(request: Request) -> str:
    # Vercel sets x-real-ip itself and drops any value the visitor sent. Anywhere
    # else a visitor could fake it, so only the connection's address counts.
    if settings.vercel:
        forwarded = request.headers.get("x-real-ip", "").strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def _key(limit: Limit, who: tuple[str, ...]) -> str:
    text = "\x1f".join((limit.name, *who))
    return hmac.new(settings.jwt_secret_key.encode(), text.encode(), hashlib.sha256).hexdigest()


def enforce(db: Session, limit: Limit, *who: str, message: str = "Too many attempts. Please try again later.") -> None:
    """Count this request, and raise 429 if there have been too many.

    Commits at once, so the count stands even if the request fails later.
    Call it before making any other change.
    """
    now = datetime.now(timezone.utc)
    fresh = insert(RateLimit).values(key=_key(limit, who), expires_at=now + limit.per, count=1)
    expired = RateLimit.expires_at <= now
    row = db.execute(
        fresh.on_conflict_do_update(
            index_elements=[RateLimit.key],
            set_={
                "count": case((expired, 1), else_=RateLimit.count + 1),
                "expires_at": case((expired, now + limit.per), else_=RateLimit.expires_at),
            },
        ).returning(RateLimit.count, RateLimit.expires_at)
    ).one()
    if random.random() < 0.01:
        db.query(RateLimit).filter(expired).delete(synchronize_session=False)
    db.commit()

    if row.count > limit.requests:
        wait = max(1, int((row.expires_at - now).total_seconds()))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message, headers={"Retry-After": str(wait)}
        )


def enforce_codes(db: Session, purpose: str, account_id, session_version: int) -> None:
    """Counted for the account, wherever the attempts come from: only someone with the password gets this far.

    A new password raises the version and so starts a new count. Otherwise whoever
    knows the old password could keep the operator out.
    """
    who = (purpose, str(account_id), str(session_version))
    enforce(db, SECOND_STEP, *who, message="Too many attempts. Please wait 15 minutes and try again.")
    enforce(
        db, SECOND_STEP_PER_DAY, *who,
        message="Too many attempts today. Reset your password to try again now: someone else may know it.",
    )
