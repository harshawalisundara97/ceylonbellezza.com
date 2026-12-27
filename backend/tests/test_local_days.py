"""CBZ-010: a day in the console is a day in Sri Lanka, not in UTC."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app import localtime
from app.auth.security import create_access_token
from app.localtime import SALON_TZ, day_start
from app.models import Booking, Salon, Service

DAY = date(2026, 11, 10)


@pytest.fixture()
def listed(client, db_session):
    """Adds bookings at the given Sri Lankan times; returns a function that lists them by reference."""
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    service = Service(salon_id=salon.id, name="Cut", description="", category="hair", price=1500, duration_minutes=30)
    db_session.add(service)
    db_session.commit()
    for reference, when in {
        "night before": datetime(2026, 11, 9, 23, 30, tzinfo=SALON_TZ),
        "early": datetime(2026, 11, 10, 0, 30, tzinfo=SALON_TZ),
        "late": datetime(2026, 11, 10, 23, 30, tzinfo=SALON_TZ),
        "next day": datetime(2026, 11, 11, 0, 30, tzinfo=SALON_TZ),
    }.items():
        db_session.add(
            Booking(
                salon_id=salon.id, service_id=service.id, customer_name="Jane", customer_phone="0771234567",
                customer_email="jane@example.com", gender="female", scheduled_at=when,
                ends_at=when + timedelta(minutes=30), price=1500, reference=reference,
            )
        )
    db_session.commit()
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})

    def _listed(**params):
        response = client.get("/dashboard/bookings", params=params, headers={"Authorization": f"Bearer {token}"})
        return [booking["reference"] for booking in response.json()]

    return _listed


def test_date_filter_covers_the_whole_local_day(listed):
    assert listed(from_date=DAY.isoformat(), to_date=DAY.isoformat()) == ["early", "late"]


def test_default_start_is_the_local_today(listed, monkeypatch):
    monkeypatch.setattr(localtime, "today", lambda: DAY)

    assert listed() == ["early", "late", "next day"]


def test_local_midnight_in_utc():
    assert day_start(DAY) == datetime(2026, 11, 9, 18, 30, tzinfo=timezone.utc)
