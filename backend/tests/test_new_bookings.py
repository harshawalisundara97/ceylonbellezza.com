"""CBZ-086: the console hears about new online bookings."""

from datetime import datetime, timedelta, timezone

import pytest

from app.models import Booking, Salon, Service, Staff
from tests.conftest import member_token, open_every_day

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=4, minute=0, second=0, microsecond=0)


@pytest.fixture(autouse=True)
def many_visitors(monkeypatch):
    monkeypatch.setattr("app.routers.public.enforce", lambda *args, **kwargs: None)


@pytest.fixture()
def salons(db_session):
    made = [Salon(slug=slug, name=slug, category="unisex", address="1 Main St", city="Colombo") for slug in ("one", "two")]
    db_session.add_all(made)
    db_session.flush()
    for salon in made:
        service = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
        db_session.add_all([service, *(Staff(salon_id=salon.id, name=name, bio="", services=[service]) for name in ("Amal", "Nadeesha"))])
        open_every_day(db_session, salon)
    return made


@pytest.fixture()
def staff(db_session, salons):
    return {s.name: s.id for s in db_session.query(Staff).filter_by(salon_id=salons[0].id)}


@pytest.fixture()
def book(client, db_session, salons):
    def _book(n=0, staff_id=None, salon=0):
        service = db_session.query(Service).filter_by(salon_id=salons[salon].id).one()
        answer = client.post(f"/salons/{salons[salon].slug}/bookings", json={
            "service_id": str(service.id), "staff_id": str(staff_id) if staff_id else None, "gender": "female",
            "scheduled_at": (START + timedelta(minutes=30 * n)).isoformat(),
            "customer_name": "Jane", "customer_phone": f"07712345{n:02}", "customer_email": f"jane{n}@example.com",
        })
        assert answer.status_code == 201, answer.text
        return answer.json()

    return _book


@pytest.fixture()
def news(client, salons):
    def _news(since=None, role="owner", staff_id=None):
        headers = {"Authorization": f"Bearer {member_token(salons[0], role, staff_id)}"}
        answer = client.get("/dashboard/bookings/new", params={"since": since} if since else {}, headers=headers)
        assert answer.status_code == 200, answer.text
        return answer.json()

    return _news


def test_a_new_booking_is_counted_and_announced_once(book, news):
    before = news()
    assert (before["waiting"], before["arrived"]) == (0, 0)
    book()

    after = news(before["latest"])
    assert (after["waiting"], after["arrived"]) == (1, 1)
    again = news(after["latest"])
    assert (again["waiting"], again["arrived"]) == (1, 0)


def test_what_was_there_on_opening_the_console_is_only_counted(book, news):
    book(0)
    book(1)

    assert (news()["waiting"], news()["arrived"]) == (2, 0)


def test_an_answer_lowers_the_count(client, book, news, salons):
    booking = book()
    headers = {"Authorization": f"Bearer {member_token(salons[0], 'owner')}"}
    client.patch(f"/dashboard/bookings/{booking['id']}", json={"status": "confirmed"}, headers=headers)

    assert news()["waiting"] == 0


def test_an_automatically_confirmed_booking_is_announced_but_needs_no_answer(db_session, salons, book, news):
    salons[0].confirms_automatically = True
    db_session.commit()
    before = news()
    book()

    after = news(before["latest"])
    assert (after["waiting"], after["arrived"]) == (0, 1)


def test_a_new_time_from_the_client_is_announced(client, book, news):
    booking = book()
    seen = news()["latest"]
    moved = client.post(
        "/booking/reschedule", json={"scheduled_at": (START + timedelta(hours=3)).isoformat()}, headers={"X-Booking-Token": booking["manage_token"]}
    )

    assert moved.status_code == 200 and news(seen)["arrived"] == 1


def test_the_salons_own_entries_are_not_news(client, db_session, salons, news):
    before = news()
    service = db_session.query(Service).filter_by(salon_id=salons[0].id).one()
    made = client.post(
        "/dashboard/bookings",
        json={"service_id": str(service.id), "scheduled_at": START.isoformat(), "customer_name": "W", "customer_phone": "0771234567", "gender": "female"},
        headers={"Authorization": f"Bearer {member_token(salons[0], 'owner')}"},
    )

    assert made.status_code == 201 and news(before["latest"]) == before


def test_a_stylist_only_hears_about_their_own(book, news, staff):
    before = news(role="stylist", staff_id=staff["Amal"])
    book(0, staff["Nadeesha"])
    assert news(before["latest"], "stylist", staff["Amal"]) == before

    book(1, staff["Amal"])
    after = news(before["latest"], "stylist", staff["Amal"])
    assert (after["waiting"], after["arrived"]) == (1, 1)
    assert news(role="manager")["waiting"] == 2


def test_another_salons_bookings_are_not_counted(book, news):
    book(salon=1)

    assert news()["waiting"] == 0


def test_requests_for_a_time_that_has_passed_are_not_counted(db_session, book, news):
    book()
    booking = db_session.query(Booking).one()
    booking.scheduled_at -= timedelta(days=5)
    booking.ends_at -= timedelta(days=5)
    db_session.commit()

    assert news()["waiting"] == 0


def test_only_the_salon_can_ask(client):
    assert client.get("/dashboard/bookings/new").status_code == 401


def test_a_time_without_a_zone_is_refused(client, salons):
    headers = {"Authorization": f"Bearer {member_token(salons[0], 'owner')}"}
    assert client.get("/dashboard/bookings/new", params={"since": "2027-01-01T10:00:00"}, headers=headers).status_code == 422
