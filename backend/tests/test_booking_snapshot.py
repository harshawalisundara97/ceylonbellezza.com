"""CBZ-002: a booking keeps the price, length and reference it was made with."""

from datetime import datetime, timedelta, timezone
from itertools import count

from app.models import Salon, Service
from tests.conftest import open_every_day, owner_token

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)


def _setup(db_session):
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon)
    service = Service(salon_id=salon.id, name="Colour", description="", category="hair", price=5000, duration_minutes=60)
    db_session.add(service)
    db_session.commit()
    token = owner_token(salon)
    return salon, service, {"Authorization": f"Bearer {token}"}


PEOPLE = count()  # one person can't have many bookings waiting: see test_false_bookings.py


def _book(client, salon, service, when=START):
    person = next(PEOPLE)
    response = client.post(
        f"/salons/{salon.slug}/bookings",
        json={
            "service_id": str(service.id),
            "scheduled_at": when.isoformat(),
            "customer_name": "Jane Doe",
            "customer_phone": f"077{person:07}",
            "customer_email": f"jane{person}@example.com",
            "gender": "female",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_editing_a_service_does_not_change_existing_bookings(client, db_session):
    salon, service, headers = _setup(db_session)
    _book(client, salon, service)

    client.patch(
        f"/dashboard/services/{service.id}",
        json={"name": "Colour", "category": "hair", "price": 9000, "duration_minutes": 90},
        headers=headers,
    )

    listed = client.get("/dashboard/bookings", headers=headers).json()[0]
    assert listed["price"] == 5000
    assert listed["duration_minutes"] == 60


def test_each_booking_has_its_own_readable_reference(client, db_session):
    salon, service, _ = _setup(db_session)

    references = {_book(client, salon, service, START + timedelta(hours=i))["reference"] for i in range(5)}

    assert len(references) == 5
    for reference in references:
        assert reference.startswith("CB-") and len(reference) == 11
        assert not set(reference[3:]) & set("01ILOU")  # easily misread
