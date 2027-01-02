"""CBZ-088: one visit with several services. Visits are made here as a route would make them."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app import reports
from app.booking_choice import check_visit
from app.booking_link import token_for
from app.booking_rules import SlotUnavailable, lock_salon, parts_of, place
from app.models import Booking, BookingService, Salon, TimeOff
from app.period import period
from app.routers.bookings_dashboard import _schedule_to_move
from app.schedule import Schedule
from app.schemas.booking import ChosenService
from tests.conftest import TestSessionLocal, member_token, owner_token
from tests.test_schedule import DAY, World, at


class Visits(World):
    def __init__(self, client, db):
        super().__init__(client, db)
        self.opens("09:00", "17:00")
        self.cut, self.colour = self.add_service("Cut", 30), self.service
        self.cut.price, self.colour.price = 1500, 4000
        db.commit()

    def visit(self, clock, *chosen, db=None):
        """Each choice is a service, or a service with a stylist."""
        db = db or self.db
        salon = db.get(Salon, self.salon.id)
        pairs = [c if isinstance(c, tuple) else (c, None) for c in chosen]
        choices = [ChosenService(service_id=service.id, staff_id=member and member.id) for service, member in pairs]
        parts = check_visit(salon, choices, db)
        lock_salon(db, salon.id)
        parts = Schedule(db, salon, parts, DAY, DAY).assign(at(clock))
        booking = Booking(
            salon_id=salon.id, customer_name="Jane", customer_phone="0771234567", customer_email="jane@example.com", gender="female",
            status="confirmed",
        )
        place(booking, at(clock), parts)
        db.add(booking)
        db.commit()
        return booking

    def owner(self, method, path, **body):
        return self.client.request(method, path, headers={"Authorization": f"Bearer {owner_token(self.salon)}"}, **body)

    def who(self, booking):
        self.db.refresh(booking)
        return [(part.staff_id, f"{part.starts_at.astimezone(at('09:00').tzinfo):%H:%M}") for part in booking.services]


@pytest.fixture()
def salon(client, db_session):
    return Visits(client, db_session)


@pytest.fixture()
def pair(salon):
    """Ann only cuts, Bea only colours."""
    return salon.hire("Ann", services=[salon.cut]), salon.hire("Bea", services=[salon.colour])


def test_services_follow_each_other_with_their_own_price_and_stylist(salon, pair):
    ann, bea = pair
    booking = salon.visit("10:00", salon.cut, salon.colour)

    assert salon.who(booking) == [(ann.id, "10:00"), (bea.id, "10:30")]
    assert [part.price for part in booking.services] == [1500, 4000]
    assert (booking.scheduled_at, booking.ends_at, booking.price) == (at("10:00"), at("11:30"), 5500)
    assert (booking.service_id, booking.staff_id, booking.duration_minutes) == (salon.cut.id, ann.id, 90)


@pytest.mark.parametrize("taken, fits", [("09:30", True), ("09:45", False), ("11:00", False), ("11:30", True)])
def test_refused_when_a_later_service_does_not_fit(salon, pair, taken, fits):
    salon.visit(taken, salon.colour)  # Bea, for an hour
    if fits:
        salon.visit("10:00", salon.cut, salon.colour)
        return
    with pytest.raises(SlotUnavailable):
        salon.visit("10:00", salon.cut, salon.colour)
    salon.db.rollback()
    assert salon.db.query(Booking).count() == 1


def test_a_stylist_is_only_busy_during_their_own_part(salon, pair):
    salon.visit("10:00", salon.cut, salon.colour)

    assert "10:30" in salon.times(service=salon.cut) and "10:15" not in salon.times(service=salon.cut)
    assert "09:30" in salon.times(service=salon.colour) and "11:00" not in salon.times(service=salon.colour)
    assert salon.book("11:00", service=salon.colour).status_code == 409


def test_the_whole_visit_ends_before_closing(salon, pair):
    salon.visit("15:30", salon.cut, salon.colour)
    with pytest.raises(SlotUnavailable):
        salon.visit("16:30", salon.cut, salon.colour)


def test_time_off_during_a_later_service(salon, pair):
    salon.save(TimeOff(salon_id=salon.salon.id, staff_id=pair[1].id, first_day=DAY, last_day=DAY, start_time="11:00", end_time="12:00"))
    with pytest.raises(SlotUnavailable):
        salon.visit("10:00", salon.cut, salon.colour)
    salon.db.rollback()
    salon.visit("12:00", salon.cut, salon.colour)


def test_anyone_is_one_person_for_the_whole_visit_when_possible(salon):
    both = [salon.cut, salon.colour]
    salon.hire("Ann", services=[salon.cut])
    bea = salon.hire("Bea", services=both)
    salon.visit("09:00", (salon.cut, bea))  # Bea has more that day, but can do it all

    assert salon.who(salon.visit("10:00", *both)) == [(bea.id, "10:00"), (bea.id, "10:30")]


def test_the_chosen_stylist_does_their_service(salon):
    both = [salon.cut, salon.colour]
    ann, bea = salon.hire("Ann", services=both), salon.hire("Bea", services=both)
    booking = salon.visit("10:00", (salon.cut, ann), (salon.colour, bea))
    assert salon.who(booking) == [(ann.id, "10:00"), (bea.id, "10:30")]


def test_a_salon_without_a_team_does_one_after_the_other(salon):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    assert salon.who(booking) == [(None, "10:00"), (None, "10:30")]
    with pytest.raises(SlotUnavailable):
        salon.visit("11:00", salon.cut)


def test_the_same_service_twice(salon, pair):
    assert salon.visit("10:00", salon.cut, salon.cut).price == 3000


@pytest.mark.parametrize("number", [0, 6])
def test_one_to_five_services(salon, number):
    with pytest.raises(HTTPException) as refused:
        check_visit(salon.salon, [ChosenService(service_id=salon.cut.id)] * number, salon.db)
    assert refused.value.status_code == 422


def test_two_at_once_cannot_share_a_stylist(salon, pair):
    """Different first stylists and start times, but both need Bea at 11:00."""
    dan = salon.hire("Dan", services=[salon.cut])
    wanted = [("10:30", (salon.cut, pair[0]), salon.colour), ("10:15", (salon.cut, dan), salon.colour)] * 3
    salon.db.commit()

    def attempt(visit):
        with TestSessionLocal() as db:
            try:
                return bool(salon.visit(*visit, db=db))
            except SlotUnavailable:
                return False

    for row in (salon.salon, salon.cut, salon.colour, pair[0], dan):
        salon.db.refresh(row)
        salon.db.expunge(row)  # threads only read them
    salon.db.commit()
    with ThreadPoolExecutor(6) as pool:
        assert sorted(pool.map(attempt, wanted)) == [False] * 5 + [True]


def test_the_client_moves_all_of_it_as_agreed(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    salon.cut.price, salon.cut.duration_minutes = 9999, 120  # from now on, not for this visit
    salon.db.commit()
    headers = {"X-Booking-Token": token_for(booking.id)}

    times = salon.client.get("/booking/availability", params={"from_date": DAY.isoformat(), "days": 1}, headers=headers).json()["days"][0]["times"]
    assert len(times) == 26  # 09:00 to 15:30 on the quarter hour, without the time it has now
    moved = salon.client.post("/booking/reschedule", json={"scheduled_at": at("10:15").isoformat()}, headers=headers)

    assert moved.status_code == 200, moved.text
    assert (moved.json()["duration_minutes"], moved.json()["price"]) == (90, 5500)
    assert salon.who(booking) == [(pair[0].id, "10:15"), (pair[1].id, "10:45")]


def test_the_salon_moves_it_and_changes_the_first_stylist(salon, pair):
    dan = salon.hire("Dan", services=[salon.cut, salon.colour])
    booking = salon.visit("10:00", (salon.cut, pair[0]), (salon.colour, pair[1]))

    response = salon.owner("POST", f"/dashboard/bookings/{booking.id}/move", json={"scheduled_at": at("14:00").isoformat(), "staff_id": str(dan.id)})

    assert response.status_code == 200, response.text
    assert salon.who(booking) == [(dan.id, "14:00"), (pair[1].id, "14:30")]


def test_a_chosen_stylist_is_never_swapped_quietly(salon, pair):
    """Ann may stop cutting between the check of the choice and the move."""
    booking = salon.visit("10:00", salon.cut, salon.colour)
    salon.hire("Dan", services=[salon.cut])
    pair[0].services = []
    salon.db.commit()
    chosen = lambda member: _schedule_to_move(salon.db, salon.salon, booking, salon.cut, member and member.id, DAY, DAY)

    assert not chosen(pair[0]).is_possible(at("14:00"))
    assert chosen(None).is_possible(at("14:00"))


def test_someone_else_takes_over_a_service_its_stylist_stopped_doing(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    dan = salon.hire("Dan", services=[salon.colour])
    pair[1].services = []
    salon.db.commit()
    headers = {"X-Booking-Token": token_for(booking.id)}

    assert salon.client.post("/booking/reschedule", json={"scheduled_at": at("13:00").isoformat()}, headers=headers).status_code == 200
    assert salon.who(booking) == [(pair[0].id, "13:00"), (dan.id, "13:30")]


def test_reopening_needs_every_stylist(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    reopen = lambda status: salon.owner("PATCH", f"/dashboard/bookings/{booking.id}", json={"status": status}).status_code
    assert reopen("cancelled") == 200
    other = salon.visit("11:00", salon.colour)
    assert reopen("confirmed") == 409

    other.status = "cancelled"
    salon.db.commit()
    assert reopen("confirmed") == 200


def test_every_stylist_of_the_visit_sees_it_and_nobody_else(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    dan = salon.hire("Dan", services=[salon.cut])

    def seen_by(member):
        headers = {"Authorization": f"Bearer {member_token(salon.salon, 'stylist', member.id)}"}
        listed = salon.client.get("/dashboard/bookings", params={"from_date": DAY.isoformat()}, headers=headers).json()
        changed = salon.client.patch(f"/dashboard/bookings/{booking.id}", json={"status": "confirmed"}, headers=headers)
        return [row["id"] for row in listed], changed.status_code

    assert seen_by(pair[0]) == seen_by(pair[1]) == ([str(booking.id)], 200)
    assert seen_by(dan) == ([], 404)


def test_the_second_stylist_and_service_are_in_use(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    bea = pair[1]

    assert salon.owner("PUT", f"/dashboard/staff/{bea.id}/archived", json={"archived": True}).status_code == 409
    assert salon.owner("DELETE", f"/dashboard/staff/{bea.id}").status_code == 409
    assert salon.owner("DELETE", f"/dashboard/services/{salon.colour.id}").status_code == 409
    off = lambda start, end: salon.owner(
        "POST", "/dashboard/time-off",
        json={"staff_id": str(bea.id), "first_day": DAY.isoformat(), "last_day": DAY.isoformat(), "start_time": start, "end_time": end},
    ).json()
    assert booking.reference in str(off("11:00", "12:00"))
    assert booking.reference not in str(off("09:00", "10:30"))  # only Ann is busy then


def test_reports_give_each_service_and_stylist_their_part(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    again = salon.visit("13:00", salon.cut, salon.cut)
    booking.status = again.status = "completed"
    salon.db.commit()
    days, salon_id = period(DAY, DAY), salon.salon.id
    rows = lambda found: {row.name: (row.booked, row.completed, row.value) for row in found}

    assert rows(reports.by_service(salon.db, salon_id, days)) == {"Cut": (3, 3, 4500), "Colour": (1, 1, 4000)}
    assert rows(reports.by_staff(salon.db, salon_id, days)) == {"Ann": (2, 2, 4500), "Bea": (1, 1, 4000)}
    assert reports.value(salon.db, salon_id, days) == 8500
    assert reports.statuses(salon.db, salon_id, days)["completed"] == 2


def test_services_can_be_added_and_taken_away(salon, pair):
    booking = salon.visit("10:00", salon.cut, salon.colour)
    parts = parts_of(booking)
    for now in (parts[1:], parts + parts[:1]):
        place(booking, at("10:00"), now)
        salon.db.commit()
        salon.db.refresh(booking)
        assert parts_of(booking) == now
        assert booking.price == sum(part.price for part in now) and booking.service_id == now[0].service_id
        assert booking.ends_at - booking.scheduled_at == sum((part.length for part in now), timedelta())
    assert salon.db.query(BookingService).count() == 3


def test_deleting_a_visit_removes_its_services(salon, pair):
    salon.db.delete(salon.visit("10:00", salon.cut, salon.colour))
    salon.db.commit()
    assert salon.db.query(BookingService).count() == 0


def test_a_move_saved_meanwhile_is_seen(salon, pair):
    """Routes load a booking, wait for their turn, and refresh it."""
    booking = salon.visit("10:00", salon.cut, salon.colour)
    assert booking.services[1].starts_at == at("10:30")
    with TestSessionLocal() as other:
        same = other.get(Booking, booking.id)
        place(same, at("12:00"), parts_of(same))
        other.commit()
    salon.db.refresh(booking)
    assert booking.services[1].starts_at == at("12:30")
