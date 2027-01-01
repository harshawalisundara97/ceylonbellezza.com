"""CBZ-020: a reminder goes out once, the day before."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import localtime
from app.config import settings
from app.main import app
from app.models import Booking, Salon, Service

SECRET = {"Authorization": "Bearer a-secret-for-the-tests"}


@pytest.fixture()
def outbox(monkeypatch):
    """Who was written to. The service refuses addresses that start with "bad"."""
    monkeypatch.setattr(settings, "cron_secret", "a-secret-for-the-tests")
    monkeypatch.setattr(settings, "resend_api_key", "test-key")
    sent = []

    def post(url, *, headers, json, timeout):
        if json["to"].startswith("bad"):
            return httpx.Response(500)
        sent.append((json["to"], json["subject"]))
        return httpx.Response(200)

    monkeypatch.setattr("app.email.httpx.post", post)
    return sent


@pytest.fixture()
def book(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    service = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    db_session.add(service)
    db_session.flush()

    def _book(email, days=1, hours=10, status="confirmed"):
        start = localtime.day_start(localtime.today() + timedelta(days=days)) + timedelta(hours=hours)
        booking = Booking(
            salon_id=salon.id, service_id=service.id, customer_name="Jane", customer_phone="0771234567", customer_email=email,
            gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status=status,
        )
        db_session.add(booking)
        db_session.commit()
        return booking

    return _book


def test_reminds_confirmed_visits_of_tomorrow_once(client, book, outbox):
    book("early@x.lk", hours=0)
    book("late@x.lk", hours=23)
    for email, more in {
        "today@x.lk": {"days": 0}, "after@x.lk": {"days": 2, "hours": 0}, "pending@x.lk": {"status": "pending"}, "cancelled@x.lk": {"status": "cancelled"}, "": {},
    }.items():
        book(email, **more)
    assert client.get("/jobs/reminders", headers=SECRET).json() == {"queued": 2, "sent": 2, "waiting": 0}
    assert outbox == [(f"{who}@x.lk", "Tomorrow: your appointment at One") for who in ("early", "late")]
    assert client.get("/jobs/reminders", headers=SECRET).json()["sent"] == 0 and len(outbox) == 2


def test_two_runs_at_once_send_one_each(book, outbox, client, own_sessions):
    for n in range(8):
        book(f"c{n}@x.lk", hours=9 + n)
    caller = TestClient(app)
    with ThreadPoolExecutor(4) as pool:
        runs = list(pool.map(lambda _: caller.get("/jobs/reminders", headers=SECRET).json()["queued"], range(4)))
    assert sum(runs) == 8 and len(set(outbox)) == len(outbox) == 8


def test_a_moved_visit_is_reminded_again(client, book, outbox, db_session):
    booking = book("jane@x.lk")
    client.get("/jobs/reminders", headers=SECRET)
    booking.scheduled_at += timedelta(hours=2)
    db_session.commit()
    assert client.get("/jobs/reminders", headers=SECRET).json()["sent"] == 1


def test_a_failed_one_is_tried_again_and_stops_nobody(client, book, outbox, db_session):
    book("bad@x.lk", hours=9)
    book("jane@x.lk")
    assert client.get("/jobs/reminders", headers=SECRET).json() == {"queued": 2, "sent": 1, "waiting": 1}
    assert client.get("/jobs/reminders", headers=SECRET).json() == {"queued": 0, "sent": 0, "waiting": 1}  # not yet: see test_messages.py


def test_not_marked_while_email_is_not_set_up(client, book, outbox, monkeypatch):
    book("jane@x.lk")
    monkeypatch.setattr(settings, "resend_api_key", "")
    assert client.get("/jobs/reminders", headers=SECRET).json() == {"queued": 0, "sent": 0, "waiting": 0}
    monkeypatch.setattr(settings, "resend_api_key", "test-key")
    assert client.get("/jobs/reminders", headers=SECRET).json() == {"queued": 1, "sent": 1, "waiting": 0}


def test_not_for_suspended_salons(client, book, outbox, db_session):
    book("jane@x.lk")
    db_session.query(Salon).update({"status": "suspended"})
    db_session.commit()
    assert client.get("/jobs/reminders", headers=SECRET).json()["sent"] == 0


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "Bearer "}, {"Authorization": f"Bearer {uuid.uuid4()}é".encode()}])
def test_needs_the_secret(client, book, outbox, monkeypatch, headers):
    book("jane@x.lk")
    assert client.get("/jobs/reminders", headers=headers).status_code == 401
    monkeypatch.setattr(settings, "cron_secret", "")
    assert client.get("/jobs/reminders", headers=headers).status_code == 401
    assert outbox == []
