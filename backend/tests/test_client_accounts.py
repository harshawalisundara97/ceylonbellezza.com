"""CBZ-051: clients sign in by email link and see only what belongs to that address."""

import re
from datetime import datetime, timedelta, timezone

import pytest

from app.auth.security import create_access_token
from app.booking_link import booking_id_from
from app.config import settings
from app.models import Booking, Client, Salon, Service
from tests.conftest import owner_token, platform_token


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add(Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30))
    db_session.commit()
    return salon


@pytest.fixture()
def book(db_session, salon):
    def _book(email, days=1):
        start = datetime.now(timezone.utc) + timedelta(days=days)
        booking = Booking(
            salon_id=salon.id, service_id=db_session.query(Service).first().id, customer_name="Jane", customer_phone="0771234567",
            customer_email=email, gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000,
        )
        db_session.add(booking)
        db_session.commit()
        return booking

    return _book


@pytest.fixture()
def ask(client, outbox):
    def _ask(email):
        assert client.post("/client/sign-in-link", json={"email": email}).status_code == 202
        return re.search(r"/account#([\w.-]+)", outbox[-1]["text"]).group(1)

    return _ask


@pytest.fixture()
def use(client):
    return lambda token: client.post("/client/sign-in", json={"token": token})


@pytest.fixture()
def signed_in(ask, use):
    return lambda email="jane@example.com": {"Authorization": f"Bearer {use(ask(email)).json()['access_token']}"}


def test_history_is_for_the_proven_address_only(client, book, signed_in):
    later, earlier = book("Jane@Example.com", days=2), book("jane@example.com", days=-5)
    book("someone@example.com")
    found = client.get("/client/bookings", headers=signed_in("JANE@example.com")).json()
    assert found["total"] == 2
    assert [b["reference"] for b in found["bookings"]] == [later.reference, earlier.reference]
    assert booking_id_from(found["bookings"][0]["token"]) == later.id
    assert client.get("/client/bookings", headers=signed_in("new@example.com")).json() == {"bookings": [], "total": 0}


def test_history_in_pages(client, book, signed_in):
    for day in range(3):
        book("jane@example.com", days=day + 1)
    headers = signed_in()
    pages = [client.get("/client/bookings", params={"skip": s, "limit": 2}, headers=headers).json() for s in (0, 2)]
    assert [len(p["bookings"]) for p in pages] == [2, 1] and pages[1]["total"] == 3


def test_link_works_once_and_ends_earlier_ones(ask, use):
    first, second = ask("jane@example.com"), ask("jane@example.com")
    assert [use(second).status_code, use(second).status_code, use(first).status_code] == [200, 400, 400]


def test_no_account_until_the_link_is_used(ask, use, db_session):
    token = ask("jane@example.com")
    assert db_session.query(Client).count() == 0
    use(token)
    assert db_session.query(Client).one().email == "jane@example.com"


def test_expired_or_foreign_tokens(client, salon, use, signed_in):
    claims = {"sub": "jane@example.com", "n": 0, "use": "client-sign-in"}
    session = signed_in()["Authorization"].removeprefix("Bearer ")
    for token in (create_access_token(claims, lifetime=timedelta(minutes=-1)), session, owner_token(salon), "x"):
        assert use(token).status_code == 400


def test_sessions_do_not_mix_with_the_consoles(client, salon, ask, signed_in):
    link = {"Authorization": f"Bearer {ask('jane@example.com')}"}
    for headers in ({}, link, {"Authorization": f"Bearer {owner_token(salon)}"}, {"Authorization": f"Bearer {platform_token()}"}):
        assert client.get("/client/bookings", headers=headers).status_code == 401
    mine = signed_in()
    for path in ("/dashboard/bookings", "/admin/salons", "/admin/reviews"):
        assert client.get(path, headers=mine).status_code == 401
    assert client.post("/auth/refresh", headers=mine).status_code == 401


def test_sign_out_everywhere(client, signed_in):
    headers = signed_in()
    assert client.get("/client/me", headers=headers).json() == {"email": "jane@example.com"}
    assert client.post("/client/end-sessions", headers=headers).status_code == 204
    assert client.get("/client/me", headers=headers).status_code == 401


def test_favourites(client, salon, signed_in, db_session):
    jane, amal = signed_in(), signed_in("amal@example.com")
    for _ in range(2):
        assert client.put("/client/favourites/one", headers=jane).status_code == 204
    names = lambda headers: [s["name"] for s in client.get("/client/favourites", headers=headers).json()]
    assert (names(jane), names(amal)) == (["One"], [])
    assert client.put("/client/favourites/nowhere", headers=jane).status_code == 404

    client.delete("/client/favourites/one", headers=amal)
    assert names(jane) == ["One"]
    salon.status = "suspended"
    db_session.commit()
    assert names(jane) == []
    client.delete("/client/favourites/one", headers=jane)
    salon.status = "active"
    db_session.commit()
    assert names(jane) == []


def test_links_are_limited_per_address_asked_for(client, ask):
    for _ in range(5):
        ask("jane@example.com")
    assert client.post("/client/sign-in-link", json={"email": "JANE@example.com"}).status_code == 429


def test_says_so_when_email_is_not_set_up(client, monkeypatch, outbox):
    monkeypatch.setattr(settings, "resend_api_key", "")
    assert client.post("/client/sign-in-link", json={"email": "jane@example.com"}).status_code == 503


def test_bad_address(client):
    assert client.post("/client/sign-in-link", json={"email": "jane"}).status_code == 422
