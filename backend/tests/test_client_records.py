"""CBZ-056: one record for each client of a salon."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.client_records import phone_key
from app.models import AuditEntry, Booking, Salon, Service, Staff
from tests.conftest import member_token, open_every_day, owner_token

NOW = datetime.now(timezone.utc).replace(second=0, microsecond=0)


def _make(db_session, slug):
    salon = Salon(slug=slug, name=slug, category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    open_every_day(db_session, salon, "00:00", "23:59")
    service = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    db_session.add(service)
    db_session.add_all(Staff(salon_id=salon.id, name=name, bio="", services=[service]) for name in ("Amal", "Nadeesha"))
    db_session.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return _make(db_session, "one")


@pytest.fixture()
def book(db_session, salon):
    def _book(name, email="", phone="0771234567", days=-1, status="completed", staff=None, at=None):
        at = at or salon
        start = NOW + timedelta(days=days)
        booking = Booking(
            salon_id=at.id, service_id=db_session.query(Service).filter_by(salon_id=at.id).one().id,
            staff_id=db_session.query(Staff).filter_by(salon_id=at.id, name=staff).one().id if staff else None,
            customer_name=name, customer_phone=phone, customer_email=email, gender="female",
            scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status=status,
        )
        db_session.add(booking)
        db_session.commit()
        return booking

    return _book


def _caller(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path="", body=None: client.request(method, f"/dashboard/clients{path}", json=body, headers=headers)


@pytest.fixture()
def call(client, salon):
    return _caller(client, salon)


def _names(answer):
    return [c["name"] for c in answer.json()["clients"]]


@pytest.mark.parametrize("phone", ["077 123 4567", "+94 77 123 4567", "0094771234567", "0771234567", "(077) 123-4567"])
def test_ways_to_write_a_number(phone):
    assert phone_key(phone) == "0771234567"


def test_new_bookings_find_their_client(client, salon, call, db_session):
    service = db_session.query(Service).one()
    when = (NOW + timedelta(days=2)).replace(hour=5, minute=0)
    people = [("Jane", "Jane@Example.com", "0771234567"), ("Jane P", "jane@example.com", "0770000000"), ("Brother", "b@example.com", "0771234567")]
    for hour, (name, email, phone) in enumerate(people):
        answer = client.post(f"/salons/{salon.slug}/bookings", json={
            "service_id": str(service.id), "scheduled_at": (when + timedelta(hours=hour)).isoformat(),
            "customer_name": name, "customer_phone": phone, "customer_email": email, "gender": "female",
        })
        assert answer.status_code == 201 and "client_record_id" not in answer.json()
    found = call("GET", "?sort=name").json()
    # The same address is one person, with their newest details. A shared phone is not.
    assert [(c["name"], c["phone"]) for c in found["clients"]] == [("Brother", "0771234567"), ("Jane P", "0770000000")]


def test_older_bookings_are_attached_and_counted(book, call):
    book("Jane", "jane@example.com", days=-30)
    book("Jane", "jane@example.com", days=-2)
    book("Jane", "jane@example.com", days=-1, status="no_show")
    book("Jane", "jane@example.com", days=-3, status="cancelled")
    book("Jane", "jane@example.com", days=3, status="confirmed")
    book("Phone only", "", "077 999 9999")
    book("Phone Only", "", "+94779999999", days=-5)
    listed = call("GET").json()
    assert (listed["total"], [(c["name"], c["visits"]) for c in listed["clients"]]) == (2, [("Jane", 2), ("Phone only", 2)])
    jane = call("GET", f"/{listed['clients'][0]['id']}").json()
    assert (jane["upcoming"], jane["cancelled"], jane["no_shows"], jane["completed_value"]) == (1, 1, 1, 2000)
    assert datetime.fromisoformat(jane["last_visit"]) == NOW - timedelta(days=2)
    assert datetime.fromisoformat(jane["next_visit"]) == NOW + timedelta(days=3)
    history = call("GET", f"/{jane['id']}/bookings?limit=2&skip=1").json()
    assert history["total"] == 5 and [b["status"] for b in history["bookings"]] == ["no_show", "completed"]


def test_search_sort_and_pages(book, call):
    for i, name in enumerate(["Cara", "amali", "Bina"]):
        book(name, f"{name}@x.lk", f"07100000{i}0", days=-10 + i)
    book("amali", "amali@x.lk", days=-20)
    assert _names(call("GET", "?sort=name")) == ["amali", "Bina", "Cara"]
    assert _names(call("GET", "?sort=visits"))[0] == "amali"
    assert _names(call("GET")) == ["Bina", "amali", "Cara"]
    assert _names(call("GET", "?sort=name&skip=1&limit=1")) == ["Bina"]
    assert _names(call("GET", "?q=BIN")) == ["Bina"]
    assert _names(call("GET", "?q=%2B94710000020")) == ["Bina"]
    assert _names(call("GET", "?q=%25")) == []  # a percent sign is only that


def test_merge_moves_everything_and_later_bookings_follow(book, call, client, salon, db_session):
    book("Jane", "jane@example.com")
    book("Jane P", "work@example.com", days=-3)
    jane, work = call("GET").json()["clients"]
    assert [d["id"] for d in call("GET", f"/{jane['id']}").json()["possible_duplicates"]] == [work["id"]]
    call("PUT", f"/{jane['id']}/notes", {"notes": "Allergic to ammonia"})
    call("PUT", f"/{work['id']}/notes", {"notes": "Likes tea"})

    merged = call("POST", f"/{jane['id']}/merge", {"other_id": work["id"]}).json()
    assert (merged["name"], merged["visits"], merged["notes"]) == ("Jane", 2, "Allergic to ammonia\n\nLikes tea")
    assert merged["possible_duplicates"] == [] and call("GET", f"/{work['id']}").status_code == 404
    book("Jane at work", "work@example.com", days=-1)
    assert [(c["id"], c["visits"]) for c in call("GET").json()["clients"]] == [(jane["id"], 3)]
    assert {e.target for e in db_session.query(AuditEntry)} == {"Client record"}
    assert all(e.changes == {} for e in db_session.query(AuditEntry))


def test_merge_refuses_itself_and_too_long_notes(book, call):
    book("Jane", "jane@example.com")
    book("Work", "work@example.com")
    a, b = (c["id"] for c in call("GET").json()["clients"])
    assert call("POST", f"/{a}/merge", {"other_id": a}).status_code == 422
    for one in (a, b):
        assert call("PUT", f"/{one}/notes", {"notes": "x" * 3000}).status_code == 200
    assert call("POST", f"/{a}/merge", {"other_id": b}).status_code == 409
    assert call("PUT", f"/{a}/notes", {"notes": "x" * 5001}).status_code == 422


def test_salons_do_not_share_clients(book, call, client, db_session):
    two = _make(db_session, "two")
    other = _caller(client, two)
    book("Jane", "jane@example.com")
    book("Jane at two", "jane@example.com", at=two)
    mine, theirs = call("GET").json()["clients"], other("GET").json()["clients"]
    assert (len(mine), len(theirs)) == (1, 1) and mine[0]["id"] != theirs[0]["id"]
    path = f"/{theirs[0]['id']}"
    assert call("GET", path).status_code == 404
    assert call("GET", f"{path}/bookings").json() == {"bookings": [], "total": 0}
    assert call("PUT", f"{path}/notes", {"notes": "x"}).status_code == 404
    assert call("POST", f"{path}/merge", {"other_id": mine[0]["id"]}).status_code == 404
    assert call("POST", f"/{mine[0]['id']}/merge", {"other_id": theirs[0]["id"]}).status_code == 404


def test_stylists_see_their_own_clients_and_visits(book, client, call, salon, db_session):
    book("Jane", "jane@example.com", staff="Amal")
    book("Jane", "jane@example.com", staff="Nadeesha", days=-4)
    book("Hers", "hers@example.com", staff="Nadeesha")
    hers = next(c["id"] for c in call("GET").json()["clients"] if c["name"] == "Hers")
    amal = db_session.query(Staff).filter_by(name="Amal").one()
    token = member_token(salon, "stylist", amal.id)
    get = lambda path="": client.get(f"/dashboard/clients{path}", headers={"Authorization": f"Bearer {token}"})
    listed = get().json()["clients"]
    assert [(c["name"], c["visits"]) for c in listed] == [("Jane", 1)]
    assert get(f"/{listed[0]['id']}/bookings").json()["total"] == 1
    assert get(f"/{hers}").status_code == 404


def test_unknown_client(call):
    assert call("GET", f"/{uuid.uuid4()}").status_code == 404
