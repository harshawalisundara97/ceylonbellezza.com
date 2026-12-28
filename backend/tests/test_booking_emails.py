"""CBZ-013: the client and the salon hear about a booking once per event."""

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.auth.security import create_access_token
from app.models import Booking, Salon, SalonAdmin, Service, Staff
from tests.conftest import open_every_day

# 05:00 UTC is 10:30 in Sri Lanka
START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)


@pytest.fixture()
def world(client, db_session):
    salon = Salon(slug="salon-1", name="Salon One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon)
    service = Service(salon_id=salon.id, name="Colour", description="", category="hair", price=5000, duration_minutes=60)
    db_session.add_all([service, SalonAdmin(salon_id=salon.id, email="owner@example.com", password_hash="x")])
    db_session.commit()
    db_session.add(Staff(salon_id=salon.id, name="Nadeesha", bio="", services=[service]))
    db_session.commit()
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})

    class World:
        def book(self):
            return client.post(
                "/salons/salon-1/bookings",
                json={
                    "service_id": str(service.id), "scheduled_at": START.isoformat(), "customer_name": "Jane <i>Doe",
                    "customer_phone": "0771234567", "customer_email": "jane@example.com", "gender": "female",
                },
            )

        def set_status(self, booking_id, value):
            return client.patch(
                f"/dashboard/bookings/{booking_id}", json={"status": value}, headers={"Authorization": f"Bearer {token}"}
            )

    return World()


def test_request_goes_to_client_and_salon(world, outbox):
    response = world.book()

    assert response.status_code == 201 and response.json()["email_sent"] is True
    by_person = {str(message["to"]): message for message in outbox}
    assert set(by_person) == {"jane@example.com", "['owner@example.com']"} and len(outbox) == 2
    client_text = by_person["jane@example.com"]["text"]
    assert "isn't confirmed yet" in client_text and response.json()["reference"] in client_text
    assert "10:30 (Sri Lankan time)" in client_text and "Nadeesha" in client_text
    assert "0771234567" in by_person["['owner@example.com']"]["text"]
    assert all("<i>" not in message["html"] for message in outbox)


def test_each_answer_is_sent_once(world, outbox):
    booking_id = world.book().json()["id"]
    outbox.clear()

    world.set_status(booking_id, "confirmed")
    world.set_status(booking_id, "confirmed")
    assert [m["subject"] for m in outbox] == ["Confirmed: your appointment at Salon One"]

    world.set_status(booking_id, "cancelled")
    world.set_status(booking_id, "cancelled")
    assert [m["subject"] for m in outbox][1:] == ["Cancelled: your appointment at Salon One"]


def test_no_email_about_past_or_completed_visits(world, outbox, db_session):
    booking_id = world.book().json()["id"]
    outbox.clear()
    world.set_status(booking_id, "completed")
    db_session.query(Booking).update({"scheduled_at": START - timedelta(days=5), "ends_at": START - timedelta(days=4)})
    db_session.commit()
    world.set_status(booking_id, "cancelled")

    assert outbox == []


def test_refused_booking_sends_nothing(world, outbox):
    world.book()
    outbox.clear()

    assert world.book().status_code == 409
    assert outbox == []


def test_mail_failure_keeps_the_booking(world, db_session, monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr("app.email.httpx.post", fail)
    response = world.book()

    assert response.status_code == 201 and response.json()["email_sent"] is False
    assert db_session.query(Booking).count() == 1
    assert world.set_status(response.json()["id"], "confirmed").json()["status"] == "confirmed"
