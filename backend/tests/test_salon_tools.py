"""CBZ-040, 041, 045: time off, the salon's own profile, and archiving."""

from datetime import datetime, timedelta, timezone

import pytest

from app.localtime import SALON_TZ
from app.models import AuditEntry, Salon, Service, Staff
from tests.conftest import open_every_day, owner_token

# 05:00 UTC is 10:30 in Sri Lanka
START = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=5, minute=0, second=0, microsecond=0)
DAY = START.astimezone(SALON_TZ).date()
HOUR = timedelta(hours=1)
PROFILE = {"name": "New Name", "address": "2 New St", "city": "Kandy", "phone": "0112345678", "cover_image": "https://example.com/a.jpg"}


@pytest.fixture(autouse=True)
def map_lookup(monkeypatch):
    calls = []
    monkeypatch.setattr("app.onboarding.geocode_address", lambda *a: calls.append(a) or (7.29, 80.63))
    return calls


def _make_salon(db_session, slug, team=("Amal", "Nadeesha")):
    salon = Salon(slug=slug, name="Old Name", category="unisex", address="1 Main St", city="Colombo", latitude=6.9, longitude=79.8)
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon)
    service = Service(salon_id=salon.id, name="Colour", description="", category="hair", price=5000, duration_minutes=60)
    db_session.add(service)
    db_session.flush()
    db_session.add_all(Staff(salon_id=salon.id, name=name, bio="", services=[service]) for name in team)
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


def _as(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def owner(client, salon):
    return _as(client, salon)


@pytest.fixture()
def book(client, service, team):
    def _book(when=START, staff=None):
        return client.post("/salons/one/bookings", json={
            "service_id": str(service.id), "staff_id": team.get(staff), "scheduled_at": when.isoformat(), "customer_name": "Jane",
            "customer_phone": "0771234567", "customer_email": "jane@example.com", "gender": "female",
        })

    return _book


@pytest.fixture()
def times(client, service, team):
    def _times(day=DAY, staff=None):
        params = {"service_id": str(service.id), "from_date": day.isoformat(), "days": 1, **({"staff_id": team[staff]} if staff else {})}
        found = client.get("/salons/one/availability", params=params).json()["days"][0]["times"]
        return [f"{datetime.fromisoformat(t).astimezone(SALON_TZ):%H:%M}" for t in found]

    return _times


def _off(owner, **changes):
    return owner("POST", "/time-off", {"first_day": DAY.isoformat(), "last_day": DAY.isoformat(), **changes})


def test_whole_day_for_one_stylist(owner, team, times, book):
    assert _off(owner, staff_id=team["Amal"]).status_code == 201

    assert times(staff="Amal") == [] and times(staff="Nadeesha") != []
    assert book(staff="Amal").status_code == 409
    assert book().json()["staff_id"] == team["Nadeesha"]
    assert times(DAY + timedelta(days=1), "Amal") != []


def test_part_of_a_day(owner, team, times):
    _off(owner, staff_id=team["Amal"], start_time="12:00", end_time="13:00")

    free = times(staff="Amal")
    assert "11:00" in free and "13:00" in free  # may touch it on either side
    assert not {"11:15", "12:00", "12:45"} & set(free)


def test_holiday_for_the_whole_salon(owner, times, book):
    entry = _off(owner, last_day=(DAY + timedelta(days=1)).isoformat(), note="New Year").json()
    assert times() == [] and times(DAY + timedelta(days=1)) == [] and book().status_code == 409
    assert times(DAY + timedelta(days=2)) != []

    assert owner("GET", "/time-off").json()[0]["note"] == "New Year"
    assert owner("DELETE", f"/time-off/{entry['id']}").status_code == 204
    assert times() != []


def test_salon_without_a_team(client, db_session):
    salon = _make_salon(db_session, "solo", team=())
    service = db_session.query(Service).filter(Service.salon_id == salon.id).one()
    ask = lambda: client.get("/salons/solo/availability", params={"service_id": str(service.id), "from_date": DAY.isoformat(), "days": 1})
    assert ask().json()["days"][0]["times"]
    _off(_as(client, salon))
    assert ask().json()["days"][0]["times"] == []


def test_daily_break_goes_on_until_removed(owner, times):
    _off(owner, last_day=None, start_time="12:00", end_time="13:00")

    for later in (0, 1, 40):
        free = times(DAY + timedelta(days=later))
        assert "12:00" not in free and "13:00" in free


def test_existing_bookings_are_listed_and_kept(owner, book, team):
    first, second = book(staff="Amal").json(), book(staff="Nadeesha").json()
    book(START + 4 * HOUR, "Amal")

    affected = _off(owner, staff_id=team["Amal"], start_time="10:00", end_time="12:00").json()["bookings_affected"]
    assert affected == [first["reference"]]
    assert set(_off(owner, start_time="11:00", end_time="11:15").json()["bookings_affected"]) == {first["reference"], second["reference"]}
    assert {b["status"] for b in owner("GET", "/bookings").json()} == {"pending"}


@pytest.mark.parametrize("bad", [
    {"last_day": (DAY - timedelta(days=1)).isoformat()}, {"start_time": "10:00"}, {"start_time": "12:00", "end_time": "11:00"},
    {"last_day": None}, {"start_time": "25:00", "end_time": "26:00"}, {"note": "x" * 101},
])
def test_time_off_that_makes_no_sense(owner, bad):
    assert _off(owner, **bad).status_code == 422


def test_profile_changes_show_on_the_public_page(client, owner, map_lookup, db_session):
    assert owner("GET", "/salon").json()["name"] == "Old Name"
    assert owner("PUT", "/salon", {**PROFILE, "slug": "stolen"}).json() == {**PROFILE, "slug": "one", "status": "active", "your_role": "owner", "your_staff_id": None}

    page = client.get("/salons/one").json()
    assert {k: page[k] for k in ("name", "address", "city", "phone")} == {k: PROFILE[k] for k in ("name", "address", "city", "phone")}
    assert page["template_settings"]["hero_image"] == PROFILE["cover_image"] and page["latitude"] == 7.29
    assert client.get("/salons/stolen").status_code == 404
    changes = db_session.query(AuditEntry).one().changes
    assert changes["name"] == ["Old Name", "New Name"] and "cover_photo" in changes

    owner("PUT", "/salon", PROFILE)
    assert len(map_lookup) == 1 and db_session.query(AuditEntry).count() == 1  # nothing changed the second time


def test_a_failed_lookup_drops_the_old_position(client, owner, monkeypatch):
    monkeypatch.setattr("app.onboarding.geocode_address", lambda *a: None)
    owner("PUT", "/salon", PROFILE)

    assert client.get("/salons/one").json()["latitude"] is None


@pytest.mark.parametrize("bad", [{"name": " "}, {"address": ""}, {"city": "x" * 101}, {"phone": "abc"}, {"cover_image": "javascript:x"}])
def test_bad_profile(owner, bad):
    assert owner("PUT", "/salon", {**PROFILE, **bad}).status_code == 422


def test_phone_is_hidden_with_contact_details_off(client, owner, salon, db_session):
    owner("PUT", "/salon", PROFILE)
    salon.enabled_modules = {"gallery": True, "booking": True, "contact_form": False}
    db_session.commit()

    assert client.get("/salons/one").json()["phone"] == ""


def test_archived_service(client, owner, service, book):
    booking = book().json()
    assert owner("DELETE", f"/services/{service.id}").status_code == 409
    assert owner("PUT", f"/services/{service.id}/archived", {"archived": True}).json()["archived"] is True

    assert client.get("/salons/one").json()["services"] == []
    assert client.get("/salons").json()[0]["starting_price"] is None
    assert book(START + 2 * HOUR).status_code == 422
    assert owner("GET", "/bookings").json()[0]["service_name"] == "Colour"
    move = owner("POST", f"/bookings/{booking['id']}/move", {"scheduled_at": (START + 3 * HOUR).isoformat(), "staff_id": None})
    assert move.status_code == 200  # what was booked can still be moved

    owner("PUT", f"/services/{service.id}/archived", {"archived": False})
    assert book(START + 6 * HOUR).status_code == 201


def test_archived_stylist(client, owner, book, team):
    booking = book(staff="Amal").json()
    path = f"/staff/{team['Amal']}/archived"
    refused = owner("PUT", path, {"archived": True})
    assert refused.status_code == 409 and "(1)" in refused.json()["detail"]

    owner("PATCH", f"/bookings/{booking['id']}", {"status": "cancelled"})
    assert owner("PUT", path, {"archived": True}).status_code == 200
    assert [m["name"] for m in client.get("/salons/one").json()["staff"]] == ["Nadeesha"]
    assert book(staff="Amal").status_code == 422
    assert book().json()["staff_id"] == team["Nadeesha"]
    assert book().status_code == 409  # only one person is left
    assert {b["staff_name"] for b in owner("GET", "/bookings").json()} == {"Amal", "Nadeesha"}


def test_other_salons_are_out_of_reach(client, db_session, owner, service, team):
    entry = _off(owner).json()
    other = _as(client, _make_salon(db_session, "two"))

    assert other("GET", "/time-off").json() == []
    assert other("DELETE", f"/time-off/{entry['id']}").status_code == 404
    assert _off(other, staff_id=team["Amal"]).status_code == 404
    assert other("PUT", f"/services/{service.id}/archived", {"archived": True}).status_code == 404
    assert other("PUT", f"/staff/{team['Amal']}/archived", {"archived": True}).status_code == 404
    other("PUT", "/salon", PROFILE)
    assert client.get("/salons/one").json()["name"] == "Old Name"
