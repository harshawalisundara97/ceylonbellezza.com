"""CBZ-004: a stylist can only be booked for the services they perform."""

from datetime import datetime, timedelta, timezone

import pytest

from app.auth.security import create_access_token
from app.models import Salon, Service

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)


def _salon(db_session, slug):
    salon = Salon(slug=slug, name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    services = [
        Service(salon_id=salon.id, name=name, description="", category="hair", price=1500, duration_minutes=30)
        for name in ("Cut", "Colour")
    ]
    db_session.add_all(services)
    db_session.commit()
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})
    return salon, [str(s.id) for s in services], {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def salon(db_session):
    return _salon(db_session, "salon-1")


def test_new_team_member_performs_every_service_unless_told_otherwise(client, salon):
    _, services, headers = salon

    everything = client.post("/dashboard/staff", json={"name": "Nadeesha"}, headers=headers).json()
    one = client.post("/dashboard/staff", json={"name": "Kavindi", "service_ids": services[:1]}, headers=headers).json()

    assert sorted(everything["service_ids"]) == sorted(services)
    assert one["service_ids"] == services[:1]


def test_editing_without_services_keeps_them(client, salon):
    _, services, headers = salon
    member = client.post("/dashboard/staff", json={"name": "K", "service_ids": services[:1]}, headers=headers).json()
    url = f"/dashboard/staff/{member['id']}"

    assert client.patch(url, json={"name": "Kavindi"}, headers=headers).json()["service_ids"] == services[:1]
    assert client.patch(url, json={"name": "Kavindi", "service_ids": []}, headers=headers).json()["service_ids"] == []


def test_services_of_another_salon_are_refused(client, db_session, salon):
    _, _, headers = salon
    _, other_services, _ = _salon(db_session, "salon-2")

    response = client.post("/dashboard/staff", json={"name": "K", "service_ids": other_services[:1]}, headers=headers)

    assert response.status_code == 422


def test_new_service_is_offered_by_the_existing_team(client, salon):
    _, _, headers = salon
    member = client.post("/dashboard/staff", json={"name": "Nadeesha"}, headers=headers).json()

    service = client.post(
        "/dashboard/services",
        json={"name": "Facial", "category": "skin", "price": 3000, "duration_minutes": 45},
        headers=headers,
    ).json()

    listed = client.get("/dashboard/staff", headers=headers).json()
    assert listed[0]["id"] == member["id"] and service["id"] in listed[0]["service_ids"]


def test_booking_a_stylist_for_a_service_they_do_not_offer_is_refused(client, salon):
    _, services, headers = salon
    member = client.post("/dashboard/staff", json={"name": "K", "service_ids": services[:1]}, headers=headers).json()

    response = client.post(
        "/salons/salon-1/bookings",
        json={
            "service_id": services[1], "staff_id": member["id"], "scheduled_at": START.isoformat(),
            "customer_name": "Jane", "customer_phone": "0771234567", "customer_email": "jane@example.com",
            "gender": "female",
        },
    )

    assert response.status_code == 422
    assert client.get("/salons/salon-1").json()["staff"][0]["service_ids"] == services[:1]
