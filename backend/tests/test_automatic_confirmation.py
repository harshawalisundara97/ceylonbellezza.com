"""CBZ-085: a salon can have online bookings confirmed at once."""

from datetime import datetime, timedelta, timezone

import pytest

from app.booking_limits import PER_SALON
from app.models import Booking, Salon, Service, Staff
from tests.conftest import open_every_day, owner_token

START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=4, minute=0, second=0, microsecond=0)
RULES = {"notice_hours": 0, "days_ahead": 90, "change_notice_hours": 0}


@pytest.fixture(autouse=True)
def many_visitors(monkeypatch):
    """The limit for each network address is tested in test_rate_limit.py."""
    monkeypatch.setattr("app.routers.public.enforce", lambda *args, **kwargs: None)


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    service = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    db_session.add(service)
    db_session.add_all(Staff(salon_id=salon.id, name=f"Stylist {n}", bio="", services=[service]) for n in range(4))
    open_every_day(db_session, salon)
    return salon


@pytest.fixture()
def owner(salon):
    return {"Authorization": f"Bearer {owner_token(salon)}"}


@pytest.fixture()
def switch(client, owner):
    def _switch(on):
        answer = client.put("/dashboard/booking-rules", json={**RULES, "confirms_automatically": on}, headers=owner)
        assert answer.status_code == 200 and answer.json()["confirms_automatically"] is on

    return _switch


@pytest.fixture()
def book(client, db_session, salon):
    service = str(db_session.query(Service).one().id)

    def _book(n=0, phone="0771234567"):
        return client.post("/salons/one/bookings", json={
            "service_id": service, "scheduled_at": (START + timedelta(minutes=30 * n)).isoformat(), "gender": "female",
            "customer_name": "Jane", "customer_phone": phone, "customer_email": "jane@example.com",
        })

    return _book


@pytest.fixture()
def new_emails(owner, outbox):
    """The emails since it was last asked: one to the client, one to the salon."""

    def _new():
        found = [("client" if "jane@example.com" in email["to"] else "salon", email) for email in outbox]
        outbox.clear()
        assert len(found) == len(dict(found)), "someone got two"
        return dict(found)

    return _new


def move(client, booking, n):
    at = (START + timedelta(minutes=30 * n)).isoformat()
    answer = client.post("/booking/reschedule", json={"scheduled_at": at}, headers={"X-Booking-Token": booking["manage_token"]})
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_it_is_off_until_the_salon_chooses_it(client, book, salon):
    assert client.get("/salons/one").json()["booking_rules"]["confirms_automatically"] is False
    assert book().json()["status"] == "pending"


def test_when_on_a_booking_is_confirmed_with_one_email_to_each_side(client, switch, book, new_emails, owner):
    switch(True)
    assert client.get("/salons/one").json()["booking_rules"]["confirms_automatically"] is True
    booking = book().json()

    assert booking["status"] == "confirmed" and booking["email_sent"]
    sent = new_emails()
    assert {to: email["subject"] for to, email in sent.items()} == {
        "salon": "New booking", "client": "Confirmed: your appointment at One",
    }
    assert "confirm or decline" not in sent["salon"]["text"]

    # Confirming what is confirmed already tells nobody anything.
    assert client.patch(f"/dashboard/bookings/{booking['id']}", json={"status": "confirmed"}, headers=owner).status_code == 200
    assert new_emails() == {}


def test_a_moved_booking_follows_the_same_choice(client, switch, book, new_emails):
    switch(True)
    booking = book().json()
    new_emails()

    assert move(client, booking, 2)["status"] == "confirmed"
    sent = new_emails()
    assert set(sent) == {"salon", "client"}
    assert "confirmed automatically" in sent["salon"]["text"]
    assert "is confirmed" in sent["client"]["text"]

    switch(False)
    assert move(client, booking, 4)["status"] == "pending"
    sent = new_emails()
    assert "confirm or decline" in sent["salon"]["text"]
    assert "isn't confirmed yet" in sent["client"]["text"]


def test_bookings_waiting_when_it_is_switched_on_still_need_an_answer(db_session, switch, book):
    waiting = book().json()
    switch(True)

    assert db_session.get(Booking, waiting["id"]).status == "pending"


def test_one_person_still_cannot_fill_the_calendar(switch, book):
    switch(True)
    assert [book(n).status_code for n in range(PER_SALON)] == [201] * PER_SALON

    refused = book(PER_SALON)
    assert refused.status_code == 429
    assert "waiting for an answer" not in refused.json()["detail"]
    assert book(PER_SALON, "0719876543").status_code == 429  # the same email


def test_moving_does_not_get_round_the_limit(client, switch, book):
    switch(True)
    made = [book(n).json() for n in range(PER_SALON)]
    move(client, made[0], 10)

    assert book(PER_SALON).status_code == 429


@pytest.mark.parametrize("answers", [["cancelled"], ["cancelled", "confirmed"]])
def test_what_the_salon_has_dealt_with_does_not_count(client, switch, book, owner, answers):
    switch(True)
    first = [book(n).json() for n in range(PER_SALON)][0]
    for answer in answers:
        assert client.patch(f"/dashboard/bookings/{first['id']}", json={"status": answer}, headers=owner).status_code == 200

    assert book(PER_SALON).status_code == 201


def test_a_finished_visit_does_not_count(db_session, switch, book):
    switch(True)
    for n in range(PER_SALON):
        book(n)
    for booking in db_session.query(Booking):
        booking.scheduled_at -= timedelta(days=5)
        booking.ends_at -= timedelta(days=5)
    db_session.commit()

    assert book().status_code == 201
