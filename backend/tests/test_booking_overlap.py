"""CBZ-001: a booking holds its stylist for the whole length of the service."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth.security import create_access_token
from app.database import get_db
from app.main import app
from app.models import Booking, Salon, Service, Staff
from tests.conftest import TestSessionLocal, open_every_day

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon)
    return salon


@pytest.fixture()
def service(db_session, salon):
    service = Service(salon_id=salon.id, name="Colour", description="", category="hair", price=5000, duration_minutes=60)
    db_session.add(service)
    db_session.commit()
    return service


@pytest.fixture()
def staff(db_session, salon, service):
    staff = Staff(salon_id=salon.id, name="Nadeesha", bio="", services=[service])
    db_session.add(staff)
    db_session.commit()
    return staff


def _payload(service, staff, when):
    return {
        "service_id": str(service.id),
        "staff_id": str(staff.id),
        "scheduled_at": when.isoformat(),
        "customer_name": "Jane Doe",
        "customer_phone": "0771234567",
        "customer_email": "jane@example.com",
        "gender": "female",
    }


def _headers(salon):
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})
    return {"Authorization": f"Bearer {token}"}


def _book(client, salon, service, staff, when):
    return client.post(f"/salons/{salon.slug}/bookings", json=_payload(service, staff, when))


@pytest.mark.parametrize("offset", [-59, -30, 0, 15, 59])
def test_overlapping_booking_is_refused(client, salon, service, staff, offset):
    assert _book(client, salon, service, staff, START).status_code == 201

    response = _book(client, salon, service, staff, START + timedelta(minutes=offset))

    assert response.status_code == 409


@pytest.mark.parametrize("offset", [-60, 60])
def test_back_to_back_bookings_are_allowed(client, salon, service, staff, offset):
    assert _book(client, salon, service, staff, START).status_code == 201

    assert _book(client, salon, service, staff, START + timedelta(minutes=offset)).status_code == 201


def test_another_stylist_is_not_affected(client, db_session, salon, service, staff):
    other = Staff(salon_id=salon.id, name="Kavindi", bio="", services=[service])
    db_session.add(other)
    db_session.commit()
    assert _book(client, salon, service, staff, START).status_code == 201

    assert _book(client, salon, service, other, START).status_code == 201


def test_cancelled_booking_frees_the_slot(client, salon, service, staff):
    first = _book(client, salon, service, staff, START).json()
    client.patch(f"/dashboard/bookings/{first['id']}", json={"status": "cancelled"}, headers=_headers(salon))

    assert _book(client, salon, service, staff, START).status_code == 201


def test_cancelled_booking_cannot_be_reopened_once_the_slot_is_taken(client, db_session, salon, service, staff):
    first = _book(client, salon, service, staff, START).json()
    client.patch(f"/dashboard/bookings/{first['id']}", json={"status": "cancelled"}, headers=_headers(salon))
    assert _book(client, salon, service, staff, START + timedelta(minutes=30)).status_code == 201

    response = client.patch(
        f"/dashboard/bookings/{first['id']}", json={"status": "confirmed"}, headers=_headers(salon)
    )

    assert response.status_code == 409
    db_session.expire_all()
    assert db_session.get(Booking, first["id"]).status == "cancelled"


def test_cancelled_booking_can_be_reopened_while_the_slot_is_free(client, salon, service, staff):
    first = _book(client, salon, service, staff, START).json()
    client.patch(f"/dashboard/bookings/{first['id']}", json={"status": "cancelled"}, headers=_headers(salon))

    response = client.patch(
        f"/dashboard/bookings/{first['id']}", json={"status": "confirmed"}, headers=_headers(salon)
    )

    assert response.status_code == 200


def test_changing_the_service_length_does_not_move_existing_bookings(client, db_session, salon, service, staff):
    assert _book(client, salon, service, staff, START).status_code == 201
    service.duration_minutes = 15
    db_session.commit()

    assert _book(client, salon, service, staff, START + timedelta(minutes=30)).status_code == 409


def test_simultaneous_requests_book_the_slot_once(db_session, salon, service, staff):
    def separate_session():
        session = TestSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = separate_session
    try:
        client = TestClient(app)
        payloads = [_payload(service, staff, START + timedelta(minutes=5 * i)) for i in range(6)]
        url = f"/salons/{salon.slug}/bookings"
        with ThreadPoolExecutor(6) as pool:
            codes = list(pool.map(lambda p: client.post(url, json=p).status_code, payloads))
    finally:
        app.dependency_overrides.clear()

    assert sorted(codes) == [201, 409, 409, 409, 409, 409]
