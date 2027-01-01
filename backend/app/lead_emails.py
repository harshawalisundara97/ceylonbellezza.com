"""Emails about a partner request. Call them before committing, so the request and its emails are saved together."""

from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.email import site_link
from app.messages import queue
from app.models import PlatformAdmin, SalonLead


def tell_operator(db: Session, lead: SalonLead) -> bool:
    to = settings.alert_email or [email for (email,) in db.query(PlatformAdmin.email).order_by(PlatformAdmin.email)]
    return queue(
        db,
        "partner-request",
        to,
        "New partner request",
        ["A salon would like to join Ceylon Bellezza."],
        {"Name": lead.contact_name, "Phone": lead.contact_phone, "Email": lead.contact_email, "Message": lead.message or "None"},
        ("Open partner requests", site_link("/platform/leads")),
    )


def acknowledge(db: Session, lead: SalonLead) -> bool:
    """Anyone can type any address into the form, so the email repeats nothing typed, and goes out once a day at most."""
    earlier = db.query(SalonLead.id).filter(
        func.lower(SalonLead.contact_email) == lead.contact_email.lower(),
        SalonLead.created_at > lead.created_at - timedelta(days=1),
        SalonLead.id != lead.id,
    )
    if earlier.first() is not None:
        return False
    return queue(
        db,
        "partner-request-received",
        lead.contact_email,
        "We have received your request",
        [
            "Thank you for asking to join Ceylon Bellezza. We have received your request and will contact you.",
            "If it wasn't you, you can ignore this email.",
        ],
    )
