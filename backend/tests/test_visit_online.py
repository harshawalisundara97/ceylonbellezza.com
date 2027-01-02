"""CBZ-089: a client books several services in one visit."""

from datetime import datetime, timedelta

import pytest

from app import localtime, personal_data
from app.models import Booking, SalonAdmin, TimeOff
from tests.test_schedule import DAY, at
from tests.test_visits import Visits

CLIENT = {"customer_name": "Jane Perera", "customer_phone": "0771234567", "customer_email": "jane@example.com", "gender": "female"}


def choice(chosen):
    service, member = chosen if isinstance(chosen, tuple) else (chosen, None)
    return {"service_id": str(service.id), "staff_id": str(member.id) if member else None}


class Online(Visits):
    def free(self, *chosen, **more):
        body = {"services": [choice(c) for c in chosen], "from_date": DAY.isoformat(), "days": 1, **more}
        return self.client.post("/salons/salon-1/availability", json=body)

    def starts(self, *chosen):
        answer = self.free(*chosen)
        assert answer.status_code == 200, answer.text
        return [clock_of(t) for day in answer.json()["days"] for t in day["times"]]

    def book(self, clock, first, *more):
        body = {**CLIENT, **choice(first), "more_services": [choice(c) for c in more], "scheduled_at": at(clock).isoformat()}
        return self.client.post("/salons/salon-1/bookings", json=body)


def clock_of(text):
    return f"{datetime.fromisoformat(text).astimezone(localtime.SALON_TZ):%H:%M}"


@pytest.fixture()
def salon(client, db_session):
    return Online(client, db_session)


@pytest.fixture()
def pair(salon):
    """Ann only cuts, Bea only colours."""
    return salon.hire("Ann", services=[salon.cut]), salon.hire("Bea", services=[salon.colour])


def rows(answer):
    return [(s["service_name"], s["staff_name"], clock_of(s["starts_at"]), s["price"]) for s in answer["services"]]


BOTH = [("Cut", "Ann", "10:00", 1500), ("Colour", "Bea", "10:30", 4000)]


def test_a_client_books_several_services_and_sees_each(salon, pair, client, outbox):
    salon.save(SalonAdmin(salon_id=salon.salon.id, email="owner@example.com", password_hash="x"))
    answer = salon.book("10:00", salon.cut, salon.colour)
    assert answer.status_code == 201, answer.text
    made = answer.json()
    assert rows(made) == BOTH and made["price"] == 5500

    link = {"X-Booking-Token": made["manage_token"]}
    seen = client.get("/booking", headers=link).json()
    assert rows(seen) == BOTH and seen["price"] == 5500
    assert not any("id" in key for part in seen["services"] for key in part)

    for email in outbox:  # to the salon and to the client
        assert "10:00: Cut with Ann\n10:30: Colour with Bea\nPrice: Rs. 5,500" in email["text"]
    assert len(outbox) == 2

    [copy] = personal_data.booking_details(salon.db, Booking.customer_email == CLIENT["customer_email"])
    assert [(s["service"], s["stylist"], clock_of(s["time"]), s["price"]) for s in copy["services"]] == BOTH

    moved = client.post("/booking/reschedule", json={"scheduled_at": at("13:00").isoformat()}, headers=link).json()
    assert [row[2] for row in rows(moved)] == ["13:00", "13:30"]


def test_one_service_reads_as_before(salon, pair, outbox):
    """The request of an older version of the site, and the email it gives."""
    body = {**CLIENT, "service_id": str(salon.cut.id), "scheduled_at": at("10:00").isoformat()}
    assert salon.client.post("/salons/salon-1/bookings", json=body).status_code == 201
    assert "Service: Cut\nWith: Ann\nPrice: Rs. 1,500" in outbox[0]["text"]
    assert salon.times(service=salon.cut) == salon.starts(salon.cut)


def test_only_times_when_the_whole_visit_fits(salon, pair):
    ann, bea = pair
    length = salon.cut.duration_minutes + salon.colour.duration_minutes
    last = f"{at('17:00') - timedelta(minutes=length):%H:%M}"
    assert salon.starts(salon.cut, salon.colour)[-1] == last

    salon.save(TimeOff(salon_id=salon.salon.id, staff_id=bea.id, first_day=DAY, last_day=DAY, start_time="12:00", end_time="17:00"))
    both = salon.starts(salon.cut, salon.colour)
    assert both and all(at(clock) + timedelta(minutes=length) <= at("12:00") for clock in both)
    assert salon.starts(salon.cut)[-1] == "16:30"
    assert salon.book("14:00", salon.cut, salon.colour).status_code == 409
    assert salon.db.query(Booking).count() == 0  # all of it or nothing


def test_what_a_client_may_choose(salon, pair, outbox):
    ann, bea = pair
    assert salon.free().status_code == 422
    assert salon.free(*[salon.cut] * 5).status_code == 200
    assert salon.free(*[salon.cut] * 6).status_code == 422
    assert salon.book("09:00", *[salon.cut] * 6).status_code == 422
    assert salon.free(salon.cut, days=32).status_code == 422
    for refused in (salon.free(salon.cut, (salon.colour, ann)), salon.book("10:00", salon.cut, (salon.colour, ann))):
        assert refused.status_code == 422 and "doesn't offer this service" in refused.json()["detail"]
    salon.colour.archived = True
    salon.db.commit()
    assert salon.book("10:00", salon.cut, salon.colour).status_code == 422
    assert salon.db.query(Booking).count() == 0 and not outbox


def test_closed_to_online_bookings(salon, pair, db_session):
    salon.salon.status = "suspended"
    db_session.commit()
    assert salon.free(salon.cut, salon.colour).status_code == 404
