"""CBZ-012: one sender for every email. Failures are logged, without personal data."""

import logging

import httpx
import pytest

from app import email, messages
from app.account_emails import send_invitation
from app.config import settings


def _send():
    return email.send(
        "test",
        "jane@example.com",
        "Hello\nBcc: x@example.com",
        ["Hello <b>Jane</b>"],
        {"Service": "<script>alert(1)</script>"},
        ("Open", 'https://example.com/?a="1"&b=2'),
    )


def test_text_from_people_is_escaped(outbox):
    assert _send() is True

    message = outbox[0]
    assert "<script>" not in message["html"] and "<b>Jane" not in message["html"]
    assert "&lt;script&gt;" in message["html"]
    assert 'href="https://example.com/?a=&quot;1&quot;&amp;b=2"' in message["html"]
    assert "Hello <b>Jane</b>" in message["text"]  # plain text needs no escaping
    assert "\n" not in message["subject"]


def test_sender_comes_from_settings(outbox, monkeypatch):
    monkeypatch.setattr(settings, "email_from", "Salon <hello@example.lk>")
    _send()

    assert outbox[0]["from"] == "Salon <hello@example.lk>"


def _timeout(*args, **kwargs):
    raise httpx.ConnectTimeout("could not reach jane@example.com")


@pytest.mark.parametrize(
    "post", [_timeout, lambda *a, **k: httpx.Response(422, json={"message": "jane@example.com is not allowed"})]
)
def test_failure_is_logged_without_personal_data(monkeypatch, caplog, post):
    monkeypatch.setattr("app.email.httpx.post", post)
    with caplog.at_level(logging.WARNING):
        assert _send() is False

    assert "kind=test" in caplog.text
    assert "jane" not in caplog.text.lower()


def test_nothing_is_sent_without_a_key(outbox, monkeypatch, caplog):
    monkeypatch.setattr(settings, "resend_api_key", "")

    assert _send() is False
    assert outbox == []
    assert "no RESEND_API_KEY" in caplog.text


def test_invitation_has_a_link_and_no_password(outbox, db_session):
    send_invitation(db_session, "owner@example.com", "https://example.lk/reset-password#abc", "Salon & Co")
    db_session.commit()
    messages.send_due()

    assert outbox[0]["to"] == "owner@example.com"
    assert "https://example.lk/reset-password#abc" in outbox[0]["text"] and "7 days" in outbox[0]["text"]
    assert "Salon &amp; Co" in outbox[0]["html"]
