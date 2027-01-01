"""Emails with a link to sign in or to choose a password. Call them before committing. Never log a link."""

from datetime import timedelta

from sqlalchemy.orm import Session

from app.email import site_link
from app.messages import queue


def send_invitation(db: Session, to_email: str, link: str, salon_name: str) -> bool:
    return queue(
        db,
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


def send_password_reset(db: Session, to_email: str, token: str) -> bool:
    return queue(
        db,
        "password-reset",
        to_email,
        "Reset your Ceylon Bellezza password",
        [
            "Someone asked to reset the password for this account. The link works once, for one hour.",
            "If it wasn't you, you can ignore this email. Your password stays the same.",
        ],
        button=("Choose a new password", site_link(f"/reset-password#{token}")),
        useful_for=timedelta(hours=1),
    )


def send_client_sign_in(db: Session, to_email: str, token: str) -> bool:
    return queue(
        db,
        "client-sign-in",
        to_email,
        "Your Ceylon Bellezza sign-in link",
        [
            "Use this link to see your bookings and favourite salons. It works once, for 30 minutes.",
            "If you didn't ask for it, you can ignore this email.",
        ],
        button=("Sign in", site_link(f"/account#{token}")),
        useful_for=timedelta(minutes=30),
    )
