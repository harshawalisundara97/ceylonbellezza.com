"""CBZ-061: the operator sees how the marketplace is doing, and no client."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models import Booking, Salon, Service
from tests.conftest import owner_token, platform_token

JUNE = "/admin/reports?from_date=2026-06-01&to_date=2026-06-30"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def moment(day, month=6, hour=6):
    return datetime(2026, month, day, hour, tzinfo=timezone.utc)


@pytest.fixture()
def salons(db_session):
    made = [
        Salon(slug=name.lower(), name=name, category="unisex", address="1 Main St", city="Colombo", status=status, created_at=created)
        for name, status, created in (("Busy", "active", moment(1, 5)), ("Closed", "suspended", moment(20, 5)), ("New", "active", moment(10)))
    ]
    db_session.add_all(made)
    db_session.flush()
    for salon in made:
        db_session.add(Service(id=salon.id, salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30))
    db_session.flush()

    def book(salon, start, status):
        db_session.add(Booking(
            salon_id=salon.id, service_id=salon.id, customer_name="Secret Person", customer_phone="0771234567",
            customer_email="secret@example.com", gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30),
            price=1000, status=status, reference=f"CB-{uuid.uuid4().hex[:8].upper()}",
        ))

    busy, closed, _ = made
    for day, status in ((1, "completed"), (2, "completed"), (3, "no_show"), (4, "cancelled"), (30, "confirmed")):
        book(busy, moment(day), status)
    book(busy, datetime(2026, 6, 30, 19, tzinfo=timezone.utc), "completed")  # already 1 July in Sri Lanka
    book(closed, moment(5), "completed")
    book(closed, moment(25, 5), "completed")  # in the 30 days before
    book(busy, moment(1, 5), "completed")  # before those
    db_session.commit()
    return made


def test_totals_of_a_known_month(client, salons):
    report = client.get(JUNE, headers=bearer(platform_token())).json()
    assert (report["active_salons"], report["suspended_salons"]) == (2, 1)
    assert report["now"] == {"booked": 5, "completed": 3, "no_shows": 1, "value": 3000, "salons_with_bookings": 2, "new_salons": 1}
    assert report["before"] == {"booked": 1, "completed": 1, "no_shows": 0, "value": 1000, "salons_with_bookings": 1, "new_salons": 1}
    rows = [(r["name"], r["status"], r["booked"], r["completed"], r["no_shows"], r["value"]) for r in report["salons"]]
    assert rows == [("Busy", "active", 4, 2, 1, 2000), ("Closed", "suspended", 1, 1, 0, 1000), ("New", "active", 0, 0, 0, 0)]


def test_says_nothing_about_clients(client, salons):
    text = client.get(JUNE, headers=bearer(platform_token())).text
    assert "Secret" not in text and "secret@" not in text and "0771234567" not in text and "customer" not in text


def test_only_for_operators(client, salons):
    assert client.get(JUNE).status_code == 401
    assert client.get(JUNE, headers=bearer(owner_token(salons[0]))).status_code in (401, 403)


def test_an_empty_marketplace(client):
    report = client.get(JUNE, headers=bearer(platform_token())).json()
    assert report["salons"] == [] and report["now"]["booked"] == 0 and report["now"]["value"] == 0
