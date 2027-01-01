"""Emails that are saved first and sent after the answer, so nobody waits for the email service and nothing is lost.

`queue` adds an email to the caller's transaction. Once the answer is out, the
middleware sends what the request queued. What fails is tried again with growing
waits: after other requests that send email, and by /jobs/messages.

An email is sent once even if a server stops halfway: the service ignores a repeated
Idempotency-Key for 24 hours, and everything is given up before that.
"""

import base64
import hashlib
import hmac
import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from app import email
from app.config import settings
from app.database import SessionLocal
from app.models import Message

logger = logging.getLogger(__name__)

WAITS = [timedelta(minutes=m) for m in (1, 5, 30, 120, 360)]  # after each failure; the next one is the last
LONGEST = timedelta(hours=23)
BUSY_FOR = timedelta(minutes=2)  # far longer than one attempt takes; after it another worker may try
KEEP_FOR = timedelta(days=30)
SECONDS_AFTER_ANSWER = 15

_queued: ContextVar[list[uuid.UUID] | None] = ContextVar("queued", default=None)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _cipher() -> Fernet:
    # Emails hold sign-in links, which must not be readable in the database or a backup of it.
    return Fernet(base64.urlsafe_b64encode(hmac.new(settings.jwt_secret_key.encode(), b"message", hashlib.sha256).digest()))


def queue(
    db: Session,
    kind: str,
    to: str | list[str],
    subject: str,
    paragraphs: list[str],
    details: dict[str, str] | None = None,
    button: tuple[str, str] | None = None,
    useful_for: timedelta = LONGEST,
) -> bool:
    """Call it before committing the change the email is about. Returns whether there is an email to send at all."""
    if not to:
        return False
    if not settings.resend_api_key:
        logger.warning("email not sent: kind=%s reason=no RESEND_API_KEY", kind)
        return False
    now = _now()
    content = json.dumps(email.render(to, subject, paragraphs, details, button))
    message = Message(
        id=uuid.uuid4(), kind=kind, content=_cipher().encrypt(content.encode()).decode(), next_try_at=now,
        give_up_at=now + min(useful_for, LONGEST),
    )
    db.add(message)
    queued = _queued.get()
    if queued is not None:
        queued.append(message.id)
    return True


def _take(db: Session, only: list[uuid.UUID] | None) -> Message | None:
    """Takes one that is due, so that no other worker tries it meanwhile. Nothing stays locked while it is sent."""
    now = _now()
    due = db.query(Message).filter(Message.status == "waiting", Message.next_try_at <= now)
    if only is not None:
        due = due.filter(Message.id.in_(only))
    message = due.order_by(Message.next_try_at).with_for_update(skip_locked=True).populate_existing().first()
    if message is not None:
        message.attempts += 1
        message.next_try_at = now + BUSY_FOR
    db.commit()
    return message


def _finish(db: Session, message: Message, sent: bool, hopeless: bool = False) -> None:
    now = _now()
    if sent:
        message.status, message.content = "sent", None
    elif hopeless or message.attempts > len(WAITS) or now + WAITS[message.attempts - 1] >= message.give_up_at:
        message.status, message.content = "failed", None
        logger.error("message given up: kind=%s attempts=%d", message.kind, message.attempts)
    else:
        message.next_try_at = now + WAITS[message.attempts - 1]
    db.commit()


def _try(db: Session, message: Message) -> bool:
    if _now() >= message.give_up_at or message.attempts > len(WAITS) + 1:
        _finish(db, message, sent=False, hopeless=True)
        return False
    try:
        content = json.loads(_cipher().decrypt(message.content.encode()))
    except InvalidToken:  # JWT_SECRET_KEY was changed, so the links in it are dead too
        _finish(db, message, sent=False, hopeless=True)
        return False
    db.commit()  # gives the connection back while the service is busy
    sent = email.deliver(message.kind, content, key=str(message.id))
    _finish(db, message, sent)
    return sent


def send_due(only: list[uuid.UUID] | None = None, seconds: float = 60) -> int:
    """Sends what is due, oldest first, and returns how many were accepted. Several can run at once."""
    started, sent = time.monotonic(), 0
    with SessionLocal() as db:
        while time.monotonic() - started < seconds and (message := _take(db, only)) is not None:
            sent += _try(db, message)
    return sent


def waiting(db: Session) -> int:
    return db.query(Message).filter(Message.status == "waiting").count()


def forget_old(db: Session) -> None:
    db.query(Message).filter(Message.status != "waiting", Message.next_try_at < _now() - KEEP_FOR).delete()
    db.commit()


def _after_the_answer(queued: list[uuid.UUID]) -> None:
    try:
        send_due(queued, SECONDS_AFTER_ANSWER)
        send_due(seconds=SECONDS_AFTER_ANSWER)  # and earlier ones whose time has come
    except Exception as error:  # they stay saved, and are tried again
        logger.error("messages not sent: reason=%s", type(error).__name__)


class SendMessagesMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        queued: list[uuid.UUID] = []
        _queued.set(queued)  # routes run in threads with a copy of the context, but share this list
        await self.app(scope, receive, send)
        if queued:
            await run_in_threadpool(_after_the_answer, queued)
