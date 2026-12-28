"""CBZ-003: only sensible bookings and services are accepted."""

from datetime import datetime, timedelta, timezone

import pytest

from app.auth.security import create_access_token
from app.booking_rules import BOOKING_HORIZON_DAYS
from app.models import Booking, Salon, Service
from tests.conftest import open_every_day

NOW = datetime.now(timezone.utc)
VALID_TIME = (NOW + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)


@pytest.fixture()
def book(client, db_session):
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon)
    service = Service(salon_id=salon.id, name="Cut", description="", category="hair", price=1500, duration_minutes=30)
    db_session.add(service)
    db_session.commit()

    def _book(**changes):
        payload = {
            "service_id": str(service.id),
            "scheduled_at": VALID_TIME.isoformat(),
            "customer_name": "Jane Doe",
            "customer_phone": "077 123 4567",
            "customer_email": "jane@example.com",
            "gender": "female",
        }
        return client.post("/salons/salon-1/bookings", json={**payload, **changes})

    return _book


@pytest.mark.parametrize(
    "when",
    [
        NOW - timedelta(days=1),
        NOW - timedelta(minutes=2),
        NOW + timedelta(days=BOOKING_HORIZON_DAYS + 2),
        VALID_TIME + timedelta(seconds=30),
    ],
    ids=["yesterday", "just gone", "too far ahead", "part of a minute"],
)
def test_impossible_times_are_refused(book, db_session, when):
    response = book(scheduled_at=when.isoformat())

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert db_session.query(Booking).count() == 0


def test_time_without_a_timezone_is_refused(book):
    assert book(scheduled_at=VALID_TIME.replace(tzinfo=None).isoformat()).status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"customer_name": "   "},
        {"customer_name": "x" * 151},
        {"customer_name": "Jane\nBcc: someone"},
        {"customer_phone": "call me"},
        {"customer_phone": "12345"},
        {"customer_phone": "0" * 16},
        {"customer_email": "not-an-email"},
        {"customer_email": ""},
    ],
)
def test_bad_contact_details_are_refused(book, changes):
    assert book(**changes).status_code == 422


@pytest.mark.parametrize("phone", ["0771234567", "+94 77 123 4567", "(011) 234-5678", "+44 20 7946 0958"])
def test_common_phone_formats_are_accepted(book, phone):
    assert book(customer_phone=phone).status_code == 201


def test_contact_details_are_tidied(book):
    body = book(customer_name="  Jane Doe ", customer_phone=" 0771234567 ", customer_email=" jane@Example.com ").json()

    assert (body["customer_name"], body["customer_phone"], body["customer_email"]) == (
        "Jane Doe",
        "0771234567",
        "jane@example.com",
    )


@pytest.mark.parametrize(
    "changes",
    [{"price": -1}, {"price": 10_000_000}, {"duration_minutes": 0}, {"duration_minutes": 1000}, {"name": " "}, {"category": ""}],
)
def test_bad_service_details_are_refused(client, db_session, changes):
    salon = Salon(slug="salon-2", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})
    payload = {"name": "Cut", "category": "hair", "price": 1500, "duration_minutes": 30, **changes}

    response = client.post("/dashboard/services", json=payload, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 422
