"""CBZ-082: one phone number or email can't fill a salon's calendar with bookings nobody has answered."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app.booking_limits import OVERALL, PER_SALON
from app.models import Booking, Salon, Service, Staff
from tests.conftest import open_every_day, owner_token

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=4, minute=0, second=0, microsecond=0)


@pytest.fixture(autouse=True)
def many_visitors(monkeypatch):
    """The limit for each network address is tested in test_rate_limit.py."""
    monkeypatch.setattr("app.routers.public.enforce", lambda *args, **kwargs: None)


@pytest.fixture()
def salons(db_session):
    made = [Salon(slug=f"salon-{n}", name=f"Salon {n}", category="unisex", address="Addr", city="Galle") for n in range(3)]
    db_session.add_all(made)
    db_session.flush()
    for salon in made:
        service = Service(salon_id=salon.id, name="Cut", description="", category="hair", price=1000, duration_minutes=30)
        db_session.add(service)
        db_session.add_all(Staff(salon_id=salon.id, name=f"Stylist {n}", bio="", services=[service]) for n in range(4))
        open_every_day(db_session, salon)
    return made


@pytest.fixture()
def book(client, db_session, salons):
    services = {s.salon_id: str(s.id) for s in db_session.query(Service)}
    slugs = [(salon.slug, services[salon.id]) for salon in salons]

    def _book(n, phone="0771234567", email="jane@example.com", salon=0):
        slug, service = slugs[salon]
        return client.post(f"/salons/{slug}/bookings", json={
            "service_id": service, "scheduled_at": (START + timedelta(minutes=30 * n)).isoformat(), "gender": "female",
            "customer_name": "Jane", "customer_phone": phone, "customer_email": email,
        })

    return _book


def _fill(book, **who):
    assert [book(n, **who).status_code for n in range(PER_SALON)] == [201] * PER_SALON


def test_a_salon_gets_only_so_many_unanswered_bookings_from_one_person(book, db_session):
    _fill(book)
    refused = book(PER_SALON)

    assert refused.status_code == 429
    assert "Salon 0" in refused.json()["detail"] and "call the salon" in refused.json()["detail"]
    assert db_session.query(Booking).count() == PER_SALON
    assert book(PER_SALON, "0719876543", "someone@example.com").status_code == 201


@pytest.mark.parametrize("phone", ["077 123 4567", "+94 77 123 4567", "0094771234567", "+94 (0)77-123-4567", "771234567"])
def test_other_ways_to_write_the_phone_number_count_together(book, phone):
    _fill(book, email="jane@example.com")

    assert book(PER_SALON, phone, "other@example.com").status_code == 429


def test_the_email_counts_too_whatever_its_capitals(book):
    for n in range(PER_SALON):
        assert book(n, phone=f"077000000{n}").status_code == 201

    assert book(PER_SALON, "0719876543", "Jane@Example.com").status_code == 429


@pytest.mark.parametrize("answer", ["confirmed", "cancelled"])
def test_an_answer_makes_room(book, client, db_session, salons, answer):
    _fill(book)
    booking = db_session.query(Booking).first()
    headers = {"Authorization": f"Bearer {owner_token(salons[0])}"}
    assert client.patch(f"/dashboard/bookings/{booking.id}", json={"status": answer}, headers=headers).status_code == 200

    assert book(PER_SALON).status_code == 201


def test_bookings_that_are_past_do_not_count(book, db_session):
    _fill(book)
    for booking in db_session.query(Booking):
        booking.scheduled_at -= timedelta(days=5)
        booking.ends_at -= timedelta(days=5)
    db_session.commit()

    assert book(0).status_code == 201


def test_there_is_a_limit_for_all_salons_together(book):
    spread = [(n, n % 3) for n in range(OVERALL)]
    assert [book(n, salon=salon).status_code for n, salon in spread] == [201] * OVERALL

    refused = book(OVERALL, salon=0)
    assert refused.status_code == 429 and "Salon" not in refused.json()["detail"]


def test_the_salons_own_entries_are_not_limited(book, client, db_session, salons):
    _fill(book)
    service = db_session.query(Service).filter_by(salon_id=salons[0].id).one()
    headers = {"Authorization": f"Bearer {owner_token(salons[0])}"}
    made = [
        client.post("/dashboard/bookings", headers=headers, json={
            "service_id": str(service.id), "scheduled_at": (START + timedelta(minutes=30 * n)).isoformat(), "gender": "female",
            "customer_name": "Jane", "customer_phone": "0771234567",
        }).status_code
        for n in range(PER_SALON, PER_SALON + 5)
    ]

    assert made == [201] * 5


def test_simultaneous_requests_cannot_pass_the_limits(book, own_sessions, db_session):
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda n: book(n, salon=n % 3).status_code, range(OVERALL + 6)))

    assert sorted(answers) == [201] * OVERALL + [429] * 6
