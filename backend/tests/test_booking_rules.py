"""CBZ-084: each salon sets the shortest notice, how far ahead and the last time to change a booking."""

from datetime import datetime, time, timedelta, timezone

import pytest

from app import booking_emails, localtime, messages
from app.booking_link import token_for
from app.models import AuditEntry, Booking, Salon, Service
from tests.conftest import member_token, open_every_day, owner_token

DEFAULTS = {"notice_hours": 0, "days_ahead": 90, "change_notice_hours": 0, "confirms_automatically": False}


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon, "00:00", "23:45")
    return salon


@pytest.fixture()
def service(db_session, salon):
    service = Service(salon_id=salon.id, name="Haircut", category="hair", price=1000, duration_minutes=30)
    db_session.add(service)
    db_session.commit()
    return service


@pytest.fixture()
def rules(client, salon):
    def _save(status=200, **changes):
        answer = client.put("/dashboard/booking-rules", json={**DEFAULTS, **changes}, headers={"Authorization": f"Bearer {owner_token(salon)}"})
        assert answer.status_code == status, answer.text
        return answer.json()

    return _save


def offered(client, salon, service, from_date=None, days=7):
    params = {"service_id": str(service.id), "days": days, **({"from_date": str(from_date)} if from_date else {})}
    answer = client.get(f"/salons/{salon.slug}/availability", params=params).json()
    return [datetime.fromisoformat(t) for day in answer["days"] for t in day["times"]], answer["last_date"]


def book(client, service, at, n=[0]):
    n[0] += 1
    return client.post(
        "/salons/one/bookings",
        json={
            "service_id": str(service.id), "scheduled_at": at.isoformat(), "customer_name": "Nimali", "gender": "female",
            "customer_phone": f"077{n[0]:07}", "customer_email": f"n{n[0]}@example.com",
        },
    )


def booked(db, salon, service, hours, status="confirmed"):
    start = datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(hours=hours)
    booking = Booking(
        salon_id=salon.id, service_id=service.id, customer_name="Nimali", customer_phone="0771234567", customer_email="n@example.com",
        gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status=status,
    )
    db.add(booking)
    db.commit()
    return booking, {"X-Booking-Token": token_for(booking.id)}


def quarter(moment):
    """The next quarter hour after it at which half an hour still fits before closing at 23:45."""
    found = datetime.fromtimestamp((moment.timestamp() // 900 + 1) * 900, timezone.utc)
    while found.astimezone(localtime.SALON_TZ).time() > time(23, 15):
        found += timedelta(minutes=15)
    return found


def whole_minute(moment):
    return moment.replace(second=0, microsecond=0)


def test_a_salon_starts_with_todays_rules(client, salon, service):
    answer = client.get("/dashboard/booking-rules", headers={"Authorization": f"Bearer {owner_token(salon)}"})
    times, last = offered(client, salon, service)

    assert answer.json() == DEFAULTS == client.get("/salons/one").json()["booking_rules"]
    assert times[0] == quarter(datetime.now(timezone.utc))
    assert last == str(localtime.today() + timedelta(days=90))


def test_the_shortest_notice(client, salon, service, rules):
    rules(notice_hours=5)
    limit = datetime.now(timezone.utc) + timedelta(hours=5)
    times, _ = offered(client, salon, service)

    assert times[0] == quarter(limit)
    early = book(client, service, whole_minute(limit - timedelta(minutes=1)))
    assert early.status_code == 422 and "5 hours" in early.json()["detail"]
    assert book(client, service, times[0]).status_code == 201


def test_how_far_ahead(client, salon, service, rules):
    rules(days_ahead=10)
    last_day = localtime.today() + timedelta(days=10)
    times, last = offered(client, salon, service, from_date=last_day - timedelta(days=2))

    assert last == str(last_day) and times
    assert max(times) <= datetime.now(timezone.utc) + timedelta(days=10)
    late = book(client, service, whole_minute(datetime.now(timezone.utc) + timedelta(days=10, minutes=2)))
    assert late.status_code == 422 and "10 days" in late.json()["detail"]
    assert book(client, service, max(times)).status_code == 201


def test_further_ahead_than_before(client, salon, service, rules):
    rules(days_ahead=365)
    far = localtime.today() + timedelta(days=300)
    times, _ = offered(client, salon, service, from_date=far, days=1)

    assert times and book(client, service, times[0]).status_code == 201


def test_every_offered_time_can_be_booked(client, salon, service, rules):
    rules(notice_hours=30, days_ahead=7)
    times, _ = offered(client, salon, service, days=14)
    for at in (times[0], times[len(times) // 2], times[-1]):
        assert book(client, service, at).status_code == 201


def test_the_search_by_day_follows_the_rules(client, db_session, salon, service, rules):
    def found(day):
        return client.get("/search", params={"free_on": str(day)}).json()["total"]

    tomorrow, far = localtime.today() + timedelta(days=1), localtime.today() + timedelta(days=200)
    assert (found(tomorrow), found(far)) == (1, 0)
    rules(notice_hours=72, days_ahead=365)
    assert (found(tomorrow), found(far)) == (0, 1)


def test_the_last_time_to_cancel_or_move(client, db_session, salon, service, rules):
    rules(change_notice_hours=24)
    soon, soon_link = booked(db_session, salon, service, hours=23)
    later, later_link = booked(db_session, salon, service, hours=25)

    shown = client.get("/booking", headers=soon_link).json()
    assert (shown["can_cancel"], shown["can_move"], shown["upcoming"]) == (False, False, True)
    assert client.post("/booking/cancel", headers=soon_link).status_code == 409
    assert client.get("/booking/availability", headers=soon_link).status_code == 409
    new_time = quarter(datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    assert client.post("/booking/reschedule", json={"scheduled_at": new_time}, headers=soon_link).status_code == 409

    shown = client.get("/booking", headers=later_link).json()
    assert shown["can_cancel"] and shown["can_move"]
    assert datetime.fromisoformat(shown["change_until"]) == later.scheduled_at - timedelta(hours=24)
    assert client.post("/booking/reschedule", json={"scheduled_at": new_time}, headers=later_link).status_code == 200
    assert client.post("/booking/cancel", headers=later_link).status_code == 200


def test_moving_follows_the_notice_too(client, db_session, salon, service, rules):
    rules(notice_hours=10)
    _, link = booked(db_session, salon, service, hours=48)
    early = quarter(datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()

    assert client.post("/booking/reschedule", json={"scheduled_at": early}, headers=link).status_code == 422
    first = client.get("/booking/availability", headers=link).json()
    times = [t for day in first["days"] for t in day["times"]]
    assert client.post("/booking/reschedule", json={"scheduled_at": times[0]}, headers=link).status_code == 200


def test_a_visit_that_is_over_is_not_upcoming(client, db_session, salon, service):
    _, link = booked(db_session, salon, service, hours=-2)

    shown = client.get("/booking", headers=link).json()
    assert not shown["upcoming"] and not shown["can_cancel"]


def test_the_salon_itself_is_not_held_to_the_notice(client, salon, service, rules):
    rules(notice_hours=48, days_ahead=7)
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    body = {"service_id": str(service.id), "customer_name": "Walk In", "customer_phone": "0771234567", "gender": "female"}
    soon = quarter(datetime.now(timezone.utc))
    far = datetime.combine(localtime.today() + timedelta(days=60), time(10), localtime.SALON_TZ)

    for at in (soon, far):
        assert client.post("/dashboard/bookings", json={**body, "scheduled_at": at.isoformat()}, headers=headers).status_code == 201


def test_the_salon_can_book_as_far_ahead_as_its_clients(client, salon, service, rules):
    rules(days_ahead=365)
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    day = str(localtime.today() + timedelta(days=300))
    answer = client.get("/dashboard/bookings/availability", params={"service_id": str(service.id), "from_date": day, "days": 1}, headers=headers)

    assert answer.json()["days"][0]["times"]


@pytest.mark.parametrize("wrong", [
    {"notice_hours": -1}, {"notice_hours": 169}, {"days_ahead": 6}, {"days_ahead": 366}, {"change_notice_hours": -1}, {"change_notice_hours": 169},
    {"notice_hours": 168, "days_ahead": 7},  # nothing could be booked
])
def test_rules_that_make_no_sense_are_refused(rules, wrong):
    rules(status=422, **wrong)


def test_who_can_change_them(client, db_session, salon, rules):
    def save(token):
        return client.put("/dashboard/booking-rules", json=DEFAULTS, headers={"Authorization": f"Bearer {token}"}).status_code

    other = Salon(slug="two", name="Two", category="unisex", address="x", city="Galle")
    db_session.add(other)
    db_session.commit()
    rules(notice_hours=3)

    assert save(member_token(salon, "manager")) == 200
    assert save(member_token(salon, "stylist")) == 403
    assert client.put("/dashboard/booking-rules", json=DEFAULTS).status_code == 401
    db_session.refresh(other)
    assert other.booking_notice_hours == 0
    assert db_session.query(AuditEntry).filter_by(action="booking_rules.changed").first().changes == {"booking_notice_hours": ["0", "3"]}


def test_the_reminder_does_not_offer_what_is_not_possible(client, db_session, salon, service, rules, outbox):
    booking, _ = booked(db_session, salon, service, hours=20)
    booking_emails.visit_tomorrow(db_session, booking)
    rules(change_notice_hours=24)
    booking_emails.visit_tomorrow(db_session, booking)
    db_session.commit()
    messages.send_due()
    texts = [email["text"] for email in outbox]
    assert ["cancel or move" in text for text in texts] == [True, False]
