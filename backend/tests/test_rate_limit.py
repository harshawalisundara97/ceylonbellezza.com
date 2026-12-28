"""CBZ-022: limits are shared between servers and cannot be dodged with a header."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.config import settings
from app.models import RateLimit, Salon, SalonLead
from app.rate_limit import LOGIN_PER_ACCOUNT, PARTNER_FORM, Limit, enforce
from tests.conftest import TestSessionLocal

TWO = Limit("test", 2, timedelta(minutes=5))
LEAD = {"contact_name": "A", "contact_phone": "0771234567", "contact_email": "a@example.com"}


def _login(client, email="owner@example.com", **headers):
    return client.post("/auth/salon-admin/login", json={"email": email, "password": "wrong"}, headers=headers)


def test_count_is_shared_between_connections(db_session):
    enforce(db_session, TWO, "1.1.1.1")
    other_server = TestSessionLocal()
    enforce(other_server, TWO, "1.1.1.1")

    with pytest.raises(HTTPException) as refused:
        enforce(db_session, TWO, "1.1.1.1")

    other_server.close()
    assert refused.value.status_code == 429
    assert 0 < int(refused.value.headers["Retry-After"]) <= 300


def test_others_are_not_affected_and_addresses_are_not_stored(db_session):
    for _ in range(2):
        enforce(db_session, TWO, "1.1.1.1")

    enforce(db_session, TWO, "2.2.2.2")

    assert not any("1.1.1.1" in row.key for row in db_session.query(RateLimit))


def test_count_starts_again_after_the_period(db_session):
    for _ in range(2):
        enforce(db_session, TWO, "1.1.1.1")
    db_session.query(RateLimit).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
    db_session.commit()

    enforce(db_session, TWO, "1.1.1.1")

    assert db_session.query(RateLimit).one().count == 1


def test_sign_in_attempts_are_limited_per_account(client):
    codes = [_login(client).status_code for _ in range(LOGIN_PER_ACCOUNT.requests + 1)]

    assert codes == [401] * LOGIN_PER_ACCOUNT.requests + [429]
    assert _login(client, "OWNER@example.com ").status_code == 429  # the same account, written differently
    assert _login(client, "someone.else@example.com").status_code == 401


def test_a_forged_address_does_not_help_off_vercel(client):
    codes = [_login(client, **{"x-real-ip": f"9.9.9.{n}"}).status_code for n in range(LOGIN_PER_ACCOUNT.requests + 1)]

    assert codes[-1] == 429


def test_visitors_are_told_apart_on_vercel(client, monkeypatch):
    monkeypatch.setattr(settings, "vercel", "1")
    codes = {_login(client, **{"x-real-ip": f"9.9.9.{n}"}).status_code for n in range(LOGIN_PER_ACCOUNT.requests + 1)}

    assert codes == {401}


def test_partner_form_is_limited(client, db_session):
    codes = [client.post("/leads", json=LEAD).status_code for _ in range(PARTNER_FORM.requests + 1)]

    assert codes[-1] == 429
    assert db_session.query(SalonLead).count() == PARTNER_FORM.requests


def test_bookings_are_limited(client, db_session, monkeypatch):
    monkeypatch.setattr("app.routers.public.BOOKING", TWO)
    db_session.add(Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo"))
    db_session.commit()
    payload = {
        "service_id": "00000000-0000-0000-0000-000000000000", "scheduled_at": "2030-01-01T10:00:00Z", "gender": "other",
        "customer_name": "A", "customer_phone": "0771234567", "customer_email": "a@example.com",
    }

    codes = [client.post("/salons/salon-1/bookings", json=payload).status_code for _ in range(3)]

    assert codes == [422, 422, 429]  # refused bookings count too
