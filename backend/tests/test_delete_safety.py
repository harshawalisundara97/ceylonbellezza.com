"""Deleting staff or services must never 500: linked rows are cleaned up, and
records still referenced by bookings are protected with a 409."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.auth.security import create_access_token
from app.models import Booking, Salon, Service, Staff, StaffAvailability, staff_services


def _salon_and_token(db_session):
    salon = Salon(slug="salon-del", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})
    return salon, {"Authorization": f"Bearer {token}"}


def _service_and_staff(db_session, salon):
    service = Service(salon_id=salon.id, name="Haircut", description="", category="hair", price=1500.0, duration_minutes=30)
    staff = Staff(salon_id=salon.id, name="Nadeesha", bio="")
    db_session.add_all([service, staff])
    db_session.commit()
    db_session.execute(staff_services.insert().values(staff_id=staff.id, service_id=service.id))
    db_session.commit()
    return service, staff


def _book(db_session, salon, service, staff):
    booking = Booking(
        salon_id=salon.id,
        service_id=service.id,
        staff_id=staff.id,
        customer_name="Demo Client",
        customer_phone="0770000000",
        customer_email="demo@example.com",
        gender="female",
        scheduled_at=datetime.now(timezone.utc) + timedelta(days=1),
        ends_at=datetime.now(timezone.utc) + timedelta(days=1, minutes=30),
        price=1500,
    )
    db_session.add(booking)
    db_session.commit()


def test_delete_staff_with_availability_and_services_succeeds(client, db_session):
    salon, headers = _salon_and_token(db_session)
    service, staff = _service_and_staff(db_session, salon)
    db_session.add(StaffAvailability(staff_id=staff.id, day_of_week=0, start_time="09:00", end_time="17:00"))
    db_session.commit()

    response = client.delete(f"/dashboard/staff/{staff.id}", headers=headers)

    assert response.status_code == 204
    db_session.expire_all()
    assert db_session.query(Staff).count() == 0
    assert db_session.query(StaffAvailability).count() == 0
    assert db_session.execute(staff_services.select()).first() is None
    assert db_session.query(Service).count() == 1


def test_delete_staff_with_bookings_returns_409(client, db_session):
    salon, headers = _salon_and_token(db_session)
    service, staff = _service_and_staff(db_session, salon)
    _book(db_session, salon, service, staff)

    response = client.delete(f"/dashboard/staff/{staff.id}", headers=headers)

    assert response.status_code == 409
    assert "bookings" in response.json()["detail"]
    db_session.expire_all()
    assert db_session.query(Staff).count() == 1


def test_delete_service_linked_to_staff_succeeds(client, db_session):
    salon, headers = _salon_and_token(db_session)
    service, staff = _service_and_staff(db_session, salon)

    response = client.delete(f"/dashboard/services/{service.id}", headers=headers)

    assert response.status_code == 204
    db_session.expire_all()
    assert db_session.query(Service).count() == 0
    assert db_session.execute(staff_services.select()).first() is None
    assert db_session.query(Staff).count() == 1


def test_delete_service_with_bookings_returns_409(client, db_session):
    salon, headers = _salon_and_token(db_session)
    service, staff = _service_and_staff(db_session, salon)
    _book(db_session, salon, service, staff)

    response = client.delete(f"/dashboard/services/{service.id}", headers=headers)

    assert response.status_code == 409
    assert "bookings" in response.json()["detail"]
    db_session.expire_all()
    assert db_session.query(Service).count() == 1


def test_create_salon_still_succeeds_when_geocoding_raises(client, db_session):
    token = create_access_token({"sub": "platform-1", "role": "platform_admin"})
    with patch("app.routers.salons.geocode_address", side_effect=ValueError("Must provide API key")):
        response = client.post(
            "/admin/salons",
            json={
                "slug": "no-geo-salon",
                "name": "No Geo Salon",
                "category": "unisex",
                "address": "1 Main St",
                "city": "Kandy",
                "admin_email": "owner@nogeo.example.com",
                "admin_password": "secret123",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
    assert response.status_code == 201
    body = response.json()
    assert body["latitude"] is None
    assert body["longitude"] is None
