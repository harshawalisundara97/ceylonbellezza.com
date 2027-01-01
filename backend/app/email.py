"""Sends email through Resend. Everything the site sends goes through `send`."""

import logging
from html import escape

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 5  # someone is waiting for the page while this runs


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


def send(
    kind: str,
    to: str | list[str],
    subject: str,
    paragraphs: list[str],
    details: dict[str, str] | None = None,
    button: tuple[str, str] | None = None,
) -> bool:
    """Send one email. Returns whether it was accepted, and never raises.

    `kind` names the email in the logs. Addresses, names and content are never logged.
    """
    if not to:
        return False
    if not settings.resend_api_key:
        logger.warning("email not sent: kind=%s reason=no RESEND_API_KEY", kind)
        return False
    details = details or {}
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={
                "from": settings.email_from,
                "to": to,
                "subject": " ".join(subject.split()),
                "html": _html(paragraphs, details, button),
                "text": _text(paragraphs, details, button),
            },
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


def send_invitation(to_email: str, link: str, salon_name: str) -> bool:
    return send(
        "invitation",
        to_email,
        f"Your sign-in for {salon_name} on Ceylon Bellezza",
        [
            f"You can now sign in to the console of {salon_name} on Ceylon Bellezza. First choose your password. The link works once, for 7 days.",
            "If it has run out, ask whoever invited you for a new one. If you weren't expecting this, you can ignore it.",
        ],
        {"Email": to_email},
        ("Choose your password", link),
    )


def send_password_reset(to_email: str, token: str) -> bool:
    return send(
        "password-reset",
        to_email,
        "Reset your Ceylon Bellezza password",
        [
            "Someone asked to reset the password for this account. The link works once, for one hour.",
            "If it wasn't you, you can ignore this email. Your password stays the same.",
        ],
        button=("Choose a new password", site_link(f"/reset-password#{token}")),
    )


def send_client_sign_in(to_email: str, token: str) -> bool:
    return send(
        "client-sign-in",
        to_email,
        "Your Ceylon Bellezza sign-in link",
        [
            "Use this link to see your bookings and favourite salons. It works once, for 30 minutes.",
            "If you didn't ask for it, you can ignore this email.",
        ],
        button=("Sign in", site_link(f"/account#{token}")),
    )
