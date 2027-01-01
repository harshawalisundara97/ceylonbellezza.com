"""Writes emails and hands them to Resend. To send one, use `app.messages.queue`."""

import logging
import uuid
from html import escape

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 10


def site_link(path: str) -> str:
    return settings.frontend_url.rstrip("/") + path


def _html(paragraphs: list[str], details: dict[str, str], button: tuple[str, str] | None) -> str:
    """All text is escaped here, so callers pass it as the person typed it."""
    cell = "padding:6px 16px 6px 0;vertical-align:top"
    parts = [f"<p>{escape(text)}</p>" for text in paragraphs]
    if details:
        rows = "".join(
            f'<tr><td style="{cell};color:#6b6b63">{escape(label)}</td><td style="{cell}">{escape(value)}</td></tr>'
            for label, value in details.items()
        )
        parts.append(f'<table style="border-collapse:collapse;margin:16px 0">{rows}</table>')
    if button:
        label, url = button
        parts.append(
            f'<p><a href="{escape(url)}" style="display:inline-block;padding:12px 22px;border-radius:999px;'
            f'background:#1f3a32;color:#ffffff;text-decoration:none">{escape(label)}</a></p>'
            f'<p style="font-size:13px;color:#6b6b63">Or open this address: {escape(url)}</p>'
        )
    return (
        '<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#1c1f1d;max-width:560px">'
        + "".join(parts)
        + '<p style="margin-top:28px;font-size:13px;color:#6b6b63">Ceylon Bellezza</p></div>'
    )


def _text(paragraphs: list[str], details: dict[str, str], button: tuple[str, str] | None) -> str:
    blocks = list(paragraphs)
    if details:
        blocks.append("\n".join(f"{label}: {value}" for label, value in details.items()))
    if button:
        blocks.append(f"{button[0]}: {button[1]}")
    return "\n\n".join([*blocks, "Ceylon Bellezza"])


def render(
    to: str | list[str],
    subject: str,
    paragraphs: list[str],
    details: dict[str, str] | None = None,
    button: tuple[str, str] | None = None,
) -> dict:
    """What the email service is sent. The same email must stay the same when it is tried again, the sender included."""
    details = details or {}
    return {
        "from": settings.email_from,
        "to": to,
        "subject": " ".join(subject.split()),
        "html": _html(paragraphs, details, button),
        "text": _text(paragraphs, details, button),
    }


def deliver(kind: str, content: dict, key: str) -> bool:
    """One attempt. Returns whether it was accepted, and never raises.

    `kind` names the email in the logs. Addresses, names and content are never logged.
    The service sends only once for the same `key` in 24 hours.
    """
    if not settings.resend_api_key:
        logger.warning("email not sent: kind=%s reason=no RESEND_API_KEY", kind)
        return False
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}", "Idempotency-Key": key},
            json=content,
            timeout=TIMEOUT_SECONDS,
        )
    except Exception as exc:  # an email problem must never break what the person was doing
        logger.error("email not sent: kind=%s reason=%s", kind, type(exc).__name__)
        return False
    if not response.is_success:
        # The body can repeat the address, so only the status is logged.
        logger.error("email not sent: kind=%s reason=HTTP %s", kind, response.status_code)
        return False
    return True


def send(
    kind: str,
    to: str | list[str],
    subject: str,
    paragraphs: list[str],
    details: dict[str, str] | None = None,
    button: tuple[str, str] | None = None,
) -> bool:
    """At once and only once, for alerts: they must not depend on the database. Everything else uses `app.messages.queue`."""
    return bool(to) and deliver(kind, render(to, subject, paragraphs, details, button), key=str(uuid.uuid4()))
