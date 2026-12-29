"""CBZ-037, 038, 039: the salon books, moves and closes appointments itself."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.booking_rules import STATUS_CHANGES
from app.models import AuditEntry, Booking, Salon, Service, Staff
from tests.conftest import open_every_day, owner_token

# 05:00 UTC is 10:30 in Sri Lanka
START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)
HOUR = timedelta(hours=1)


def _make_salon(db_session, slug):
    salon = Salon(slug=slug, name=f"Salon {slug}", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon, "00:00", "23:59")
    service = Service(salon_id=salon.id, name="Colour", description="", category="hair", price=5000, duration_minutes=60)
    db_session.add(service)
    db_session.flush()
    db_session.add_all(Staff(salon_id=salon.id, name=name, bio="", services=[service]) for name in ("Amal", "Nadeesha"))
    db_session.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return _make_salon(db_session, "one")


@pytest.fixture()
def service(db_session, salon):
    return db_session.query(Service).filter(Service.salon_id == salon.id).one()


@pytest.fixture()
def team(db_session, salon):
    return {m.name: str(m.id) for m in db_session.query(Staff).filter(Staff.salon_id == salon.id)}


@pytest.fixture()
def owner(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path="", body=None: client.request(method, f"/dashboard/bookings{path}", json=body, headers=headers)


@pytest.fixture()
def book(owner, service, team):
    def _book(when=START, staff="Amal", **changes):
        return owner("POST", "", {
            "service_id": str(service.id), "staff_id": team.get(staff), "scheduled_at": when.isoformat(),
            "customer_name": "Jane", "customer_phone": "0771234567", "gender": "female", **changes,
        })

    return _book


def _move(owner, booking, when, staff_id=None):
    return owner("POST", f"/{booking['id']}/move", {"scheduled_at": when.isoformat(), "staff_id": staff_id})


def test_salon_books_without_an_email(book, outbox, db_session):
    response = book()

    body = response.json()
    assert response.status_code == 201
    assert (body["status"], body["staff_name"], body["service_name"], body["price"]) == ("confirmed", "Amal", "Colour", 5000)
    assert body["email_sent"] is False and outbox == []
    assert db_session.query(AuditEntry).one().action == "booking.created"


def test_client_with_an_email_is_told(book, outbox):
    assert book(customer_email="jane@example.com").json()["email_sent"] is True
    assert outbox[0]["to"] == "jane@example.com" and "/booking#" in outbox[0]["text"]


def test_salon_cannot_double_book(book, client, service):
    assert book().status_code == 201
    assert book(START + HOUR / 2).status_code == 409
    assert book(START + HOUR / 2, staff=None).json()["staff_name"] == "Nadeesha"
    # and the client side sees both as taken
    times = client.get("/salons/one/availability", params={"service_id": str(service.id), "from_date": START.date().isoformat(), "days": 1})
    assert (START + HOUR / 2) not in [datetime.fromisoformat(t) for t in times.json()["days"][0]["times"]]


def test_walk_in_who_has_just_sat_down(book, outbox):
    just_now = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=20)
    response = book(just_now, customer_email="jane@example.com")

    # Close to midnight the appointment would run past closing time.
    assert response.status_code == 201 or response.status_code == 409
    assert outbox == []  # nothing to announce about an appointment that has begun
    assert book(just_now - HOUR).status_code == 422


@pytest.mark.parametrize("bad", [{"customer_name": ""}, {"customer_phone": "x"}, {"customer_email": "nope"}, {"gender": "x"}])
def test_bad_details(book, bad):
    assert book(**bad).status_code == 422


def test_needs_opening_hours(client, db_session):
    salon = Salon(slug="new", name="New", category="unisex", address="A", city="B")
    db_session.add(salon)
    db_session.flush()
    service = Service(salon_id=salon.id, name="Cut", description="", category="hair", price=1, duration_minutes=30)
    db_session.add(service)
    db_session.commit()
    response = client.post("/dashboard/bookings", headers={"Authorization": f"Bearer {owner_token(salon)}"}, json={
        "service_id": str(service.id), "scheduled_at": START.isoformat(), "customer_name": "J", "customer_phone": "0771234567", "gender": "male",
    })

    assert response.status_code == 409 and "opening hours" in response.json()["detail"]


def test_move_to_another_time_and_stylist(owner, book, team, outbox, db_session):
    booking = book(customer_email="jane@example.com").json()
    outbox.clear()
    response = _move(owner, booking, START + 3 * HOUR, team["Nadeesha"])

    body = response.json()
    assert response.status_code == 200
    assert (datetime.fromisoformat(body["scheduled_at"]), body["staff_name"], body["duration_minutes"]) == (START + 3 * HOUR, "Nadeesha", 60)
    assert len(outbox) == 1 and "has moved your appointment" in outbox[0]["text"]
    entry = db_session.query(AuditEntry).filter(AuditEntry.action == "booking.moved").one()
    assert entry.changes["stylist"] == ["Amal", "Nadeesha"] and entry.changes["time"][0].endswith("10:30")


def test_conflict_keeps_the_original(owner, book, team, outbox):
    booking, other = book().json(), book(START + 2 * HOUR).json()
    outbox.clear()

    assert _move(owner, booking, START + 2 * HOUR, team["Amal"]).status_code == 409
    kept = {b["id"]: b for b in owner("GET").json()}
    assert datetime.fromisoformat(kept[booking["id"]]["scheduled_at"]) == START and other["id"] in kept
    assert outbox == []


def test_can_overlap_its_own_old_time_and_keeps_length(owner, book, team, service, db_session):
    booking = book().json()
    service.duration_minutes = 120
    db_session.commit()

    assert _move(owner, booking, START + HOUR / 2, team["Amal"]).json()["duration_minutes"] == 60


def test_same_place_changes_nothing(owner, book, team, db_session, outbox):
    booking = book(customer_email="jane@example.com").json()
    outbox.clear()

    assert _move(owner, booking, START, team["Amal"]).status_code == 200
    assert outbox == [] and db_session.query(AuditEntry).filter(AuditEntry.action == "booking.moved").count() == 0


def test_closed_bookings_do_not_move(owner, book, team):
    booking = book().json()
    owner("PATCH", f"/{booking['id']}", {"status": "cancelled"})

    assert _move(owner, booking, START + HOUR, team["Amal"]).status_code == 409


def test_free_times_for_a_move_leave_the_booking_out(owner, book, team, service):
    booking = book().json()
    query = f"/availability?service_id={service.id}&staff_id={team['Amal']}&from_date={START.date()}&days=1"
    times = lambda extra="": [datetime.fromisoformat(t) for t in owner("GET", query + extra).json()["days"][0]["times"]]

    assert START not in times()
    assert START in times(f"&booking_id={booking['id']}")


def test_other_salons_are_out_of_reach(client, db_session, owner, book, service, team):
    other = _make_salon(db_session, "two")
    headers = {"Authorization": f"Bearer {owner_token(other)}"}
    booking = book().json()
    body = {"scheduled_at": (START + HOUR).isoformat(), "staff_id": None}

    assert client.post(f"/dashboard/bookings/{booking['id']}/move", json=body, headers=headers).status_code == 404
    assert client.get("/dashboard/bookings/availability", params={"service_id": str(service.id)}, headers=headers).status_code == 422
    other_staff = db_session.query(Staff).filter(Staff.salon_id == other.id).first()
    assert _move(owner, booking, START + HOUR, str(other_staff.id)).status_code == 422
    assert book(staff_id=str(other_staff.id)).status_code == 422


STATUSES = list(STATUS_CHANGES)


@pytest.mark.parametrize("started", [True, False])
@pytest.mark.parametrize("new", STATUSES)
@pytest.mark.parametrize("current", STATUSES)
def test_every_status_change(owner, book, db_session, current, new, started):
    booking = book().json()
    start = datetime.now(timezone.utc) + (-HOUR if started else HOUR)
    db_session.query(Booking).update({"status": current, "scheduled_at": start, "ends_at": start + HOUR})
    db_session.commit()

    allowed = new == current or (new in STATUS_CHANGES[current] and (started or new not in ("completed", "no_show")))
    response = owner("PATCH", f"/{booking['id']}", {"status": new})
    assert response.status_code == (200 if allowed else 409)
    assert db_session.get(Booking, uuid.UUID(booking["id"])).status == (new if allowed else current)
