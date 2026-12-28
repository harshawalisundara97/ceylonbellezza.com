"""CBZ-009: switching a feature off for a salon really turns it off."""

from datetime import datetime, timedelta, timezone

import pytest

from app.models import ContentBlock, GalleryItem, Salon, Service
from tests.conftest import open_every_day

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)


@pytest.fixture()
def make(db_session):
    def _make(modules):
        salon = Salon(
            slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo", enabled_modules=modules
        )
        db_session.add(salon)
        db_session.commit()
        service = Service(salon_id=salon.id, name="Cut", description="", category="hair", price=100, duration_minutes=30)
        db_session.add_all(
            [
                service,
                GalleryItem(salon_id=salon.id, image_url="/a.jpg", caption=""),
                ContentBlock(salon_id=salon.id, key="about_us", value="About"),
                ContentBlock(salon_id=salon.id, key="contact_info", value="Call us"),
            ]
        )
        db_session.commit()
        open_every_day(db_session, salon)
        return str(service.id)

    return _make


def _book(client, service_id):
    return client.post(
        "/salons/salon-1/bookings",
        json={
            "service_id": service_id, "scheduled_at": START.isoformat(), "customer_name": "Jane",
            "customer_phone": "0771234567", "customer_email": "jane@example.com", "gender": "female",
        },
    ).status_code


ON = {"gallery": True, "booking": True, "contact_form": True}


@pytest.mark.parametrize("modules", [ON, {}], ids=["all on", "never set"])
def test_everything_works_when_on(client, make, modules):
    service_id = make(modules)

    page = client.get("/salons/salon-1").json()

    assert page["takes_online_bookings"] and page["gallery"] and page["content"]["contact_info"]
    assert _book(client, service_id) == 201


def test_booking_off(client, make):
    service_id = make({**ON, "booking": False})

    assert client.get("/salons/salon-1").json()["takes_online_bookings"] is False
    assert client.get("/salons/salon-1/availability", params={"service_id": service_id}).status_code == 403
    assert _book(client, service_id) == 403


def test_gallery_off(client, make):
    make({**ON, "gallery": False})

    assert client.get("/salons/salon-1").json()["gallery"] == []


def test_contact_details_off(client, make):
    make({**ON, "contact_form": False})

    assert client.get("/salons/salon-1").json()["content"] == {"about_us": "About"}
