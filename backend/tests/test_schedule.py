"""CBZ-006 and CBZ-007: which times are free, and that booking agrees with the lookup."""

from datetime import datetime, time, timedelta
from itertools import count

import pytest

from app import localtime
from app.booking_rules import BOOKING_HORIZON_DAYS
from app.localtime import SALON_TZ
from app.models import Booking, Salon, SalonHours, Service, Staff, StaffAvailability

PEOPLE = count()  # one person can't have many bookings waiting: see test_false_bookings.py

# A Wednesday between 7 and 13 days ahead, so no test depends on today's weekday.
DAY = localtime.today() + timedelta(days=7 + (2 - localtime.today().weekday()) % 7)


def at(clock, day=DAY):
    return datetime.combine(day, time.fromisoformat(clock), SALON_TZ)


class World:
    def __init__(self, client, db):
        self.client, self.db = client, db
        self.salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
        db.add(self.salon)
        db.commit()
        self.service = self.add_service("Colour", 60)

    def save(self, *rows):
        self.db.add_all(rows)
        self.db.commit()
        return rows[0]

    def add_service(self, name, minutes):
        return self.save(
            Service(
                salon_id=self.salon.id, name=name, description="", category="hair", price=100, duration_minutes=minutes
            )
        )

    def opens(self, start, end, day=DAY):
        self.save(SalonHours(salon_id=self.salon.id, day_of_week=day.weekday(), start_time=start, end_time=end))

    def hire(self, name, *hours, services=None):
        member = self.save(Staff(salon_id=self.salon.id, name=name, bio="", services=services or [self.service]))
        for start, end in hours:
            self.save(StaffAvailability(staff_id=member.id, day_of_week=DAY.weekday(), start_time=start, end_time=end))
        return member

    def times(self, staff=None, service=None, day=DAY):
        params = {"service_id": str((service or self.service).id), "from_date": day.isoformat(), "days": 1}
        if staff:
            params["staff_id"] = str(staff.id)
        response = self.client.get("/salons/salon-1/availability", params=params)
        assert response.status_code == 200, response.text
        found = [t for d in response.json()["days"] for t in d["times"]]
        return [datetime.fromisoformat(t).astimezone(SALON_TZ).strftime("%H:%M") for t in found]

    def book(self, clock, staff=None, service=None, day=DAY):
        person = next(PEOPLE)
        return self.client.post(
            "/salons/salon-1/bookings",
            json={
                "service_id": str((service or self.service).id),
                "staff_id": str(staff.id) if staff else None,
                "scheduled_at": at(clock, day).isoformat(),
                "customer_name": "Jane", "customer_phone": f"077{person:07}", "customer_email": f"jane{person}@example.com",
                "gender": "female",
            },
        )


@pytest.fixture()
def world(client, db_session):
    return World(client, db_session)


def test_the_whole_appointment_fits_in_opening_hours(world):
    world.opens("09:00", "11:00")

    assert world.times() == ["09:00", "09:15", "09:30", "09:45", "10:00"]
    assert world.book("08:45").status_code == 409
    assert world.book("10:15").status_code == 409
    assert world.book("10:00").status_code == 201


def test_closed_day(world):
    world.opens("09:00", "17:00", DAY + timedelta(days=1))

    assert world.times() == []
    assert world.book("10:00").status_code == 409


def test_stylist_hours_are_limited_by_opening_hours(world):
    world.opens("10:00", "12:00")
    early = world.hire("Early", ("08:00", "11:00"))

    assert world.times(early) == ["10:00"]
    assert world.book("08:00", early).status_code == 409


def test_split_shift_does_not_run_through_the_break(world):
    member = world.hire("Split", ("09:00", "10:30"), ("11:00", "12:00"))

    assert world.times(member) == ["09:00", "09:15", "09:30", "11:00"]


def test_stylist_without_hours_follows_the_salon(world):
    world.opens("09:00", "10:00")

    assert world.times(world.hire("New")) == ["09:00"]


def test_stylist_with_hours_is_off_on_other_days(world):
    member = world.hire("Part time", ("09:00", "10:00"))

    assert world.times(member, day=DAY + timedelta(days=1)) == []


def test_no_hours_at_all_means_no_online_booking(world):
    world.hire("New")

    response = world.client.get("/salons/salon-1/availability", params={"service_id": str(world.service.id)})

    assert response.json()["takes_bookings"] is False
    assert world.book("10:00").status_code == 409


def test_anyone_gets_someone_free_and_qualified(world):
    world.opens("09:00", "12:00")
    other = world.add_service("Facial", 60)
    world.hire("A only facials", services=[other])
    busy, quiet = world.hire("B busy"), world.hire("C quiet")
    assert world.book("09:00", busy).status_code == 201

    assert world.book("11:00").json()["staff_id"] == str(quiet.id)  # fewest bookings that day
    assert world.book("09:30").json()["staff_id"] == str(quiet.id)  # the only one free
    assert world.book("09:30").status_code == 409
    assert "09:30" not in world.times()


def test_booking_without_a_stylist_uses_up_a_person(world):
    world.opens("09:00", "12:00")
    first, _ = world.hire("A"), world.hire("B")
    world.save(
        Booking(
            salon_id=world.salon.id, service_id=world.service.id, customer_name="Old", customer_phone="1",
            customer_email="old@example.com", gender="female", scheduled_at=at("09:00"), ends_at=at("10:00"), price=1,
        )
    )

    assert world.book("09:00", first).status_code == 201
    assert world.book("09:00").status_code == 409


def test_salon_without_a_team_takes_one_at_a_time(world):
    world.opens("09:00", "11:00")

    assert world.book("09:30").status_code == 201
    assert world.book("10:00").status_code == 409
    assert world.times() == []


def test_every_offered_time_can_be_booked_and_no_other(world):
    world.opens("09:00", "13:00")
    member = world.hire("A", ("09:30", "13:00"))
    assert world.book("10:45", member).status_code == 201
    offered = world.times(member)
    assert offered == ["09:30", "09:45", "11:45", "12:00"]

    quarter_hours = [f"{hour:02}:{minute:02}" for hour in range(8, 14) for minute in (0, 15, 30, 45)]
    accepted = []
    for clock in quarter_hours:
        response = world.book(clock, member)
        if response.status_code == 201:
            accepted.append(clock)
            booking = world.db.get(Booking, response.json()["id"])
            world.db.delete(booking)
            world.db.commit()
    assert accepted == offered


def test_lookup_starts_now_and_stops_at_the_booking_limit(world):
    for day in range(7):
        world.opens("00:00", "23:59", DAY + timedelta(days=day))
    now = datetime.now(SALON_TZ)

    today = world.times(day=localtime.today())
    params = {"service_id": str(world.service.id), "from_date": (now + timedelta(days=400)).date().isoformat()}

    assert all(clock > now.strftime("%H:%M") for clock in today)
    assert world.client.get("/salons/salon-1/availability", params=params).json()["days"] == []
    last = localtime.today() + timedelta(days=BOOKING_HORIZON_DAYS)
    assert all(world.book(clock, day=last).status_code == 201 for clock in world.times(day=last)[-1:])


def test_lookup_refuses_unknown_choices(world):
    url = "/salons/salon-1/availability"
    outsider = world.hire("Other", services=[world.add_service("Facial", 30)])

    assert world.client.get("/salons/nope/availability", params={"service_id": str(world.service.id)}).status_code == 404
    assert world.client.get(url, params={"service_id": str(world.salon.id)}).status_code == 422
    assert (
        world.client.get(url, params={"service_id": str(world.service.id), "staff_id": str(outsider.id)}).status_code
        == 422
    )
