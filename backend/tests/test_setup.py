"""CBZ-098: what a salon still has to do before clients can book online."""

from datetime import timedelta

import pytest

from app import localtime
from app.models import Salon, SalonHours, Service, Staff, StaffAvailability, TimeOff
from tests.conftest import member_token, open_every_day, owner_token, platform_token


@pytest.fixture()
def salon(db_session):
    """Nothing set up yet, as after an invitation."""
    salon = Salon(slug="new", name="New Salon", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


@pytest.fixture()
def setup(client, salon):
    def _read():
        answer = client.get("/dashboard/setup", headers={"Authorization": f"Bearer {owner_token(salon)}"})
        assert answer.status_code == 200
        body = answer.json()
        return body, {step["name"]: step for step in body["steps"]}

    return _read


@pytest.fixture()
def stuck(client):
    def _read():
        answer = client.get("/admin/salons/setup", headers={"Authorization": f"Bearer {platform_token()}"})
        assert answer.status_code == 200
        return {row["salon_id"]: row["missing"] for row in answer.json()}

    return _read


def add_service(db, salon, name="Haircut", minutes=30):
    service = Service(salon_id=salon.id, name=name, category="hair", price=1000, duration_minutes=minutes)
    db.add(service)
    db.commit()
    return service


def add_person(db, salon, *services):
    person = Staff(salon_id=salon.id, name="Nimali", services=list(services))
    db.add(person)
    db.commit()
    return person


def times_offered(client, salon, service):
    days = client.get(f"/salons/{salon.slug}/availability", params={"service_id": str(service.id), "days": 7}).json()["days"]
    return any(day["times"] for day in days)


def test_a_new_salon_misses_everything(setup, stuck, salon):
    body, steps = setup()

    assert list(steps) == ["profile", "services", "hours", "team"]
    assert not any(step["done"] for step in steps.values())
    assert not body["ready"] and body["online_booking"]
    assert stuck() == {str(salon.id): ["services", "hours"]}


def test_each_step_is_ticked_off_by_the_real_data(setup, db_session, salon):
    salon.phone = "0771234567"
    db_session.commit()
    assert setup()[1]["profile"]["done"]
    service = add_service(db_session, salon)
    assert setup()[1]["services"]["done"]
    open_every_day(db_session, salon)
    assert setup()[1]["hours"]["done"]
    add_person(db_session, salon, service)
    assert setup()[1]["team"]["done"]


def test_a_finished_salon_is_ready_and_bookable(client, setup, stuck, db_session, salon):
    service = add_service(db_session, salon)
    open_every_day(db_session, salon)
    add_person(db_session, salon, service)

    assert setup()[0]["ready"] and stuck() == {}
    assert times_offered(client, salon, service)


def test_a_salon_without_a_team_is_ready_too(client, setup, stuck, db_session, salon):
    service = add_service(db_session, salon)
    open_every_day(db_session, salon)
    body, steps = setup()

    assert body["ready"] and stuck() == {}
    assert steps["team"]["optional"] and not steps["team"]["done"]
    assert times_offered(client, salon, service)


def test_a_service_nobody_does_is_named(client, setup, stuck, db_session, salon):
    cut, colour = add_service(db_session, salon), add_service(db_session, salon, "Colour")
    open_every_day(db_session, salon)
    person = add_person(db_session, salon)
    assert not setup()[0]["ready"] and "team" in stuck()[str(salon.id)]

    person.services = [cut]
    db_session.commit()
    body, steps = setup()
    assert body["ready"] and stuck() == {}
    assert not steps["team"]["done"] and not steps["team"]["optional"]
    assert steps["team"]["services"] == ["Colour"]
    assert not times_offered(client, salon, colour)


def test_a_service_longer_than_the_day_is_named(client, setup, stuck, db_session, salon):
    service = add_service(db_session, salon, "Bridal", minutes=240)
    open_every_day(db_session, salon, "09:00", "12:00")
    body, steps = setup()

    assert not body["ready"] and steps["hours"]["services"] == ["Bridal"]
    assert stuck()[str(salon.id)] == ["hours"]
    assert not times_offered(client, salon, service)


def test_hours_that_miss_every_quarter_hour_do_not_count(client, setup, db_session, salon):
    service = add_service(db_session, salon)
    open_every_day(db_session, salon, "09:05", "09:35")

    assert not setup()[0]["ready"] and not times_offered(client, salon, service)


def test_working_hours_of_the_team_are_enough(client, setup, db_session, salon):
    service = add_service(db_session, salon)
    person = add_person(db_session, salon, service)
    db_session.add_all(StaffAvailability(staff_id=person.id, day_of_week=d, start_time="09:00", end_time="17:00") for d in range(7))
    db_session.commit()

    assert setup()[1]["hours"]["done"] and setup()[0]["ready"] and times_offered(client, salon, service)


def test_working_hours_outside_the_opening_hours_do_not_count(client, setup, db_session, salon):
    service = add_service(db_session, salon)
    person = add_person(db_session, salon, service)
    db_session.add(StaffAvailability(staff_id=person.id, day_of_week=0, start_time="18:00", end_time="20:00"))
    db_session.add(SalonHours(salon_id=salon.id, day_of_week=0, start_time="09:00", end_time="17:00"))
    db_session.commit()

    assert not setup()[1]["hours"]["done"] and not times_offered(client, salon, service)


def test_archived_services_and_people_do_not_count(setup, db_session, salon):
    service = add_service(db_session, salon)
    person = add_person(db_session, salon, service)
    service.archived = person.archived = True
    db_session.commit()
    steps = setup()[1]

    assert not steps["services"]["done"] and steps["team"]["optional"]


def test_a_holiday_does_not_undo_the_setup(setup, stuck, db_session, salon):
    add_service(db_session, salon)
    open_every_day(db_session, salon)
    today = localtime.today()
    db_session.add(TimeOff(salon_id=salon.id, first_day=today, last_day=today + timedelta(days=30)))
    db_session.commit()

    assert setup()[0]["ready"] and stuck() == {}


def test_salons_that_take_no_online_bookings_are_not_stuck(setup, stuck, db_session, salon):
    salon.enabled_modules = {"gallery": True, "booking": False, "contact_form": True}
    db_session.add(Salon(slug="off", name="Off", category="unisex", address="x", city="Galle", status="suspended"))
    db_session.commit()

    assert stuck() == {}
    assert not setup()[0]["online_booking"]


def test_only_for_the_people_it_concerns(client, db_session, salon):
    def ask(path, token=None):
        return client.get(path, headers={"Authorization": f"Bearer {token}"} if token else {}).status_code

    person = add_person(db_session, salon)
    assert ask("/dashboard/setup") == 401 and ask("/admin/salons/setup") == 401
    assert ask("/dashboard/setup", member_token(salon, "manager")) == 200
    assert ask("/dashboard/setup", member_token(salon, "stylist", person.id)) == 403
    assert ask("/admin/salons/setup", owner_token(salon)) == 401


def test_another_salons_data_does_not_count(setup, db_session, salon):
    other = Salon(slug="other", name="Other", category="unisex", address="x", city="Galle", phone="0771234567")
    db_session.add(other)
    db_session.commit()
    add_person(db_session, other, add_service(db_session, other))
    open_every_day(db_session, other)

    assert not any(step["done"] for step in setup()[1].values())
