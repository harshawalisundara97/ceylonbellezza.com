"""CBZ-097: the operator hears about each partner request, and the applicant knows it arrived."""

from datetime import datetime, timedelta, timezone

import pytest

from app.config import settings
from app.models import PlatformAdmin, SalonLead

REQUEST = {
    "contact_name": "Nimal Perera",
    "contact_phone": "0771112222",
    "contact_email": "nimal@example.com",
    "message": "I'd like to list my salon.",
}


@pytest.fixture(autouse=True)
def address(monkeypatch):
    monkeypatch.setattr(settings, "alert_email", "team@example.com")


def apply(client, **changes):
    answer = client.post("/leads", json={**REQUEST, **changes})
    assert answer.status_code == 201
    return answer


def to(outbox, address):
    return [email for email in outbox if address in email["to"]]


def test_both_are_told_once(client, outbox):
    apply(client)

    assert len(outbox) == 2
    (operator,), (applicant,) = to(outbox, "team@example.com"), to(outbox, "nimal@example.com")
    for typed in REQUEST.values():
        assert typed in operator["text"]
    assert "/platform/leads" in operator["text"]
    assert "request" in applicant["subject"].lower()


def test_each_request_is_reported(client, outbox):
    apply(client)
    apply(client, contact_email="other@example.com")

    assert len(to(outbox, "team@example.com")) == 2


def test_what_was_typed_is_escaped(client, outbox):
    apply(client, contact_name="<b>Nimal</b>", message='<a href="https://bad.example">Click</a>')

    (operator,) = to(outbox, "team@example.com")
    assert "<b>Nimal" not in operator["html"] and "<a href=\"https://bad.example" not in operator["html"]
    assert "&lt;b&gt;Nimal" in operator["html"]


def test_the_form_cannot_send_a_message_to_someone_else(client, outbox):
    """Anyone can type any address, so nothing typed goes there."""
    apply(client, contact_name="Win money", contact_phone="0779998888", message="Visit bad.example")

    (applicant,) = to(outbox, "nimal@example.com")
    for typed in ("Win money", "0779998888", "bad.example"):
        assert typed not in applicant["text"] + applicant["html"] + applicant["subject"]


def test_one_address_is_not_flooded(client, outbox, db_session):
    for email in ("nimal@example.com", "Nimal@Example.com", "nimal@example.com"):
        apply(client, contact_email=email)
    assert len(outbox) == 4  # three for the operator

    for lead in db_session.query(SalonLead):
        lead.created_at = datetime.now(timezone.utc) - timedelta(days=2)
    db_session.commit()
    apply(client)
    assert len(to(outbox, "nimal@example.com")) == 2


def test_a_mail_failure_does_not_lose_the_request(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "resend_api_key", "key")
    monkeypatch.setattr("app.email.deliver", lambda *args, **kwargs: False)
    apply(client)

    assert db_session.query(SalonLead).count() == 1


def test_without_an_alert_address_the_operators_are_told(client, outbox, db_session, monkeypatch):
    monkeypatch.setattr(settings, "alert_email", "")
    db_session.add_all([PlatformAdmin(email=f"{name}@example.com", password_hash="x") for name in ("one", "two")])
    db_session.commit()
    apply(client)

    (operator,) = to(outbox, "one@example.com")
    assert operator["to"] == ["one@example.com", "two@example.com"]


def test_with_nobody_to_tell_the_request_is_still_saved(client, outbox, db_session, monkeypatch):
    monkeypatch.setattr(settings, "alert_email", "")
    apply(client)

    assert len(outbox) == 1 and db_session.query(SalonLead).count() == 1
