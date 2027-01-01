"""Links with which people choose the first password of their sign-in.

An invited account has no password, so nobody can sign in to it until the link is
used. The link ends when it is used or when a new one is made, because both raise
the session version. Never log a link: whoever has it can choose the password.
"""

from datetime import timedelta

from sqlalchemy.orm import Session

from app.account_emails import send_invitation
from app.auth.security import create_access_token
from app.email import site_link
from app.models import SalonAdmin

LIFETIME = timedelta(days=7)
USE = "invitation"


def start_over(account: SalonAdmin) -> None:
    """Takes the password away, and ends sessions and earlier links."""
    account.password_hash = ""
    account.must_change_password = True
    account.end_sessions()


def deliver(db: Session, account: SalonAdmin, salon_name: str) -> dict:
    """Call it after a flush and before the commit. The link is returned too, for whoever invites to pass on if the email doesn't arrive."""
    claims = {"sub": str(account.id), "sv": account.session_version, "use": USE, "account": "salon"}
    link = site_link(f"/reset-password#{create_access_token(claims, lifetime=LIFETIME)}")
    return {"invitation_link": link, "email_sent": send_invitation(db, account.email, link, salon_name)}
