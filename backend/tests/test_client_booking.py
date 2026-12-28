"""CBZ-014, 015, 016: a client views, cancels and moves a booking with a private link."""

import base64
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.booking_link import token_for
from app.models import Booking, Salon, SalonAdmin, Service, Staff
from tests.conftest import open_every_day

# 05:00 UTC is 10:30 in Sri Lanka
START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)
HOUR = timedelta(hours=1)


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="salon-1", name="Salon One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon)
    db_session.add(SalonAdmin(salon_id=salon.id, email="owner@example.com", password_hash="x"))
    db_session.add(Service(salon_id=salon.id, name="Colour", description="", category="hair", price=5000, duration_minutes=60))
    db_session.commit()
    return salon


@pytest.fixture()
def service(db_session, salon):
    return db_session.query(Service).one()


@pytest.fixture()
def staff(db_session, salon, service):
    staff = Staff(salon_id=salon.id, name="Nadeesha", bio="", services=[service])
    db_session.add(staff)
    db_session.commit()
    return staff


@pytest.fixture()
def book(client, service, staff):
    def _book(when=START):
        response = client.post(
            "/salons/salon-1/bookings",
            json={
                "service_id": str(service.id), "scheduled_at": when.isoformat(), "customer_name": "Jane",
                "customer_phone": "0771234567", "customer_email": "jane@example.com", "gender": "female",
            },
        )
        assert response.status_code == 201
        return response.json()

    return _book


def _auth(token):
    return {"X-Booking-Token": token}


def _move(client, token, when):
    return client.post("/booking/reschedule", json={"scheduled_at": when.isoformat()}, headers=_auth(token))


def _set(db_session, **values):
    db_session.query(Booking).update(values)
    db_session.commit()


def test_link_shows_the_booking_without_contact_details(client, book, outbox):
    created = book()
    response = client.get("/booking", headers=_auth(created["manage_token"]))

    body = response.json()
    assert response.status_code == 200
    assert (body["reference"], body["service_name"], body["staff_name"]) == (created["reference"], "Colour", "Nadeesha")
    assert body["can_cancel"] and body["can_move"]
    assert "0771234567" not in response.text and "jane@example.com" not in response.text
    to_client = next(m for m in outbox if m["to"] == "jane@example.com")
    assert f"/booking#{created['manage_token']}" in to_client["text"]
    to_salon = next(m for m in outbox if m["to"] != "jane@example.com")
    assert created["manage_token"] not in to_salon["text"]


def test_anything_but_the_real_link_is_refused(client, book):
    created = book()
    real = created["manage_token"]
    raw = bytearray(base64.urlsafe_b64decode(real))
    raw[-1] ^= 1
    guesses = [
        "", "x", real[:-4], real + "AAAA", "é", created["reference"], created["id"],
        base64.urlsafe_b64encode(bytes(raw)).decode(),
        base64.urlsafe_b64encode(uuid.UUID(created["id"]).bytes + bytes(20)).decode(),
        token_for(uuid.uuid4()),  # genuine, but there is no such booking
    ]
    for guess in guesses:
        headers = {"X-Booking-Token": guess.encode()}
        assert client.get("/booking", headers=headers).status_code == 404, guess
        assert client.post("/booking/cancel", headers=headers).status_code == 404, guess


def test_cancel_frees_the_time_and_tells_both_once(client, book, outbox):
    token = book()["manage_token"]
    outbox.clear()

    first = client.post("/booking/cancel", headers=_auth(token))
    again = client.post("/booking/cancel", headers=_auth(token))

    assert first.json()["status"] == again.json()["status"] == "cancelled"
    assert not first.json()["can_cancel"] and not first.json()["can_move"]
    assert sorted(m["subject"] for m in outbox) == ["Booking cancelled by the client", "Cancelled: your appointment at Salon One"]
    book()  # the same time can be booked again


@pytest.mark.parametrize("change", [{"scheduled_at": datetime.now(timezone.utc) - timedelta(minutes=1)}, {"status": "completed"}])
def test_too_late_to_cancel_or_move(client, book, db_session, change):
    token = book()["manage_token"]
    _set(db_session, **change)

    assert client.post("/booking/cancel", headers=_auth(token)).status_code == 409
    assert _move(client, token, START + HOUR).status_code == 409
    assert client.get("/booking/availability", headers=_auth(token)).status_code == 409


def test_move_frees_the_old_time_and_needs_confirming_again(client, book, db_session, outbox):
    token = book()["manage_token"]
    _set(db_session, status="confirmed")
    outbox.clear()

    response = _move(client, token, START + HOUR)

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    booking = db_session.query(Booking).one()
    assert (booking.scheduled_at, booking.ends_at) == (START + HOUR, START + 2 * HOUR)
    assert sorted(m["subject"] for m in outbox) == ["Booking moved by the client", "Your new time at Salon One"]
    assert "10:30" in next(m for m in outbox if "moved" in m["subject"])["text"]  # the salon sees the old time
    book()


def test_can_move_by_less_than_its_own_length(client, book):
    token = book()["manage_token"]

    assert _move(client, token, START + timedelta(minutes=15)).status_code == 200


def test_taken_or_closed_time_keeps_the_old_booking(client, book, db_session, outbox):
    token = book()["manage_token"]
    book(START + HOUR)
    outbox.clear()

    assert _move(client, token, START + HOUR).status_code == 409
    assert _move(client, token, START.replace(hour=20)).status_code == 409  # 01:30 at night
    assert _move(client, token, START - timedelta(days=9)).status_code == 422
    kept = client.get("/booking", headers=_auth(token)).json()["scheduled_at"]
    assert datetime.fromisoformat(kept) == START
    assert outbox == []


def test_offered_times_are_accepted_and_leave_out_the_current_one(client, book):
    token = book()["manage_token"]
    day = START.date().isoformat()

    body = client.get("/booking/availability", params={"from_date": day, "days": 1}, headers=_auth(token)).json()
    times = [datetime.fromisoformat(t) for t in body["days"][0]["times"]]

    assert START not in times and START + timedelta(minutes=15) in times
    assert _move(client, token, times[0]).status_code == 200


def test_agreed_length_and_price_survive_a_change_to_the_service(client, book, service, db_session):
    token = book()["manage_token"]
    service.duration_minutes, service.price = 120, 9000
    db_session.commit()

    body = _move(client, token, START + HOUR).json()

    assert (body["duration_minutes"], body["price"]) == (60, 5000)


def test_stylist_is_kept_unless_they_stopped_doing_the_service(client, book, salon, service, staff, db_session):
    token = book()["manage_token"]
    other = Staff(salon_id=salon.id, name="Aruni", bio="", services=[service])
    db_session.add(other)
    db_session.commit()
    assert _move(client, token, START + HOUR).json()["staff_name"] == "Nadeesha"

    staff.services = []
    db_session.commit()
    assert _move(client, token, START + 2 * HOUR).json()["staff_name"] == "Aruni"


def test_suspended_salon_can_be_cancelled_but_not_moved(client, book, salon, db_session):
    token = book()["manage_token"]
    salon.status = "suspended"
    db_session.commit()

    body = client.get("/booking", headers=_auth(token)).json()
    assert body["can_cancel"] and not body["can_move"] and body["salon_slug"] is None
    assert _move(client, token, START + HOUR).status_code == 409
    assert client.post("/booking/cancel", headers=_auth(token)).status_code == 200
