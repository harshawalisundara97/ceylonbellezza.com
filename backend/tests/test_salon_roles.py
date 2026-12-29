"""CBZ-044: what owners, managers and stylists may do."""

import re
from datetime import datetime, timedelta, timezone

import pytest

from app.main import app
from app.models import AuditEntry, Booking, Salon, SalonAdmin, Service, Staff
from tests.conftest import member_token

# Everything stylists may call. Any other console address must refuse them, new ones included.
STYLIST = {
    ("GET", "/dashboard/bookings"), ("PATCH", "/dashboard/bookings/{booking_id}"), ("GET", "/dashboard/services"),
    ("GET", "/dashboard/staff"), ("GET", "/dashboard/staff/{staff_id}/availability"), ("GET", "/dashboard/hours"),
    ("GET", "/dashboard/salon"), ("GET", "/dashboard/clients"), ("GET", "/dashboard/clients/{client_id}"),
    ("GET", "/dashboard/clients/{client_id}/bookings"),
}
OWNER = {("DELETE", "/dashboard/clients/{client_id}"), ("GET", "/dashboard/salon/export")}
CONSOLE = [
    (method.upper(), path) for path, methods in app.openapi()["paths"].items() if path.startswith("/dashboard") for method in methods
]
PASSWORD = "a temporary one"


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add_all(Staff(salon_id=salon.id, name=name, bio="") for name in ("Amal", "Nadeesha"))
    db_session.add(Service(salon_id=salon.id, name="Cut", description="", category="hair", price=1000, duration_minutes=30))
    db_session.commit()
    return salon


@pytest.fixture()
def amal(db_session, salon):
    return db_session.query(Staff).filter_by(name="Amal").one()


@pytest.fixture()
def caller(client, salon, amal):
    def _as(role):
        headers = {"Authorization": f"Bearer {member_token(salon, role, amal.id if role == 'stylist' else None)}"}
        return lambda method, path, body=None: client.request(method, path, json=body, headers=headers)

    return _as


@pytest.fixture()
def owner(caller):
    return caller("owner")


@pytest.fixture()
def bookings(db_session, salon, amal):
    service = db_session.query(Service).one()
    other = db_session.query(Staff).filter_by(name="Nadeesha").one()
    start = datetime.now(timezone.utc) + timedelta(days=1)
    made = {}
    for name, staff_id in (("mine", amal.id), ("hers", other.id), ("nobody", None)):
        made[name] = Booking(
            salon_id=salon.id, service_id=service.id, staff_id=staff_id, customer_name=name, customer_phone="0771234567",
            customer_email="", gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status="pending",
        )
    db_session.add_all(made.values())
    db_session.commit()
    return {name: str(booking.id) for name, booking in made.items()}


def _add(owner, email="new@example.com", role="manager", **more):
    return owner("POST", "/dashboard/sign-ins", {"email": email, "password": PASSWORD, "role": role, **more})


@pytest.mark.parametrize("method,path", CONSOLE)
def test_permission_matrix(caller, method, path):
    url = re.sub(r"\{.*?\}", "00000000-0000-0000-0000-000000000000", path)
    allowed = {
        "owner": True,
        "manager": not path.startswith("/dashboard/sign-ins") and (method, path) not in OWNER,
        "stylist": (method, path) in STYLIST,
    }
    # An empty request: who is asking is checked before what they send.
    assert {role: caller(role)(method, url).status_code != 403 for role in allowed} == allowed


def test_stylist_sees_and_changes_only_their_own(caller, bookings):
    stylist = caller("stylist")

    assert [b["customer_name"] for b in stylist("GET", "/dashboard/bookings").json()] == ["mine"]
    change = lambda name: stylist("PATCH", f"/dashboard/bookings/{bookings[name]}", {"status": "confirmed"}).status_code
    assert (change("mine"), change("hers"), change("nobody")) == (200, 404, 404)
    assert len(caller("manager")("GET", "/dashboard/bookings").json()) == 3


def test_new_sign_in_must_replace_its_password(client, owner):
    assert _add(owner, "New@Example.com").json()["email"] == "new@example.com"
    login = client.post("/auth/salon-admin/login", json={"email": "new@example.com", "password": PASSWORD}).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    assert login["must_change_password"] is True
    assert client.get("/dashboard/bookings", headers=headers).status_code == 428
    assert _add(owner, "NEW@example.com").status_code == 409


def test_role_changes_and_removal_work_at_once(client, owner, amal, db_session):
    account_id = _add(owner).json()["id"]
    db_session.get(SalonAdmin, account_id).must_change_password = False
    db_session.commit()
    login = client.post("/auth/salon-admin/login", json={"email": "new@example.com", "password": PASSWORD}).json()
    ask = lambda: client.get("/dashboard/time-off", headers={"Authorization": f"Bearer {login['access_token']}"}).status_code
    assert ask() == 200

    changed = owner("PUT", f"/dashboard/sign-ins/{account_id}/role", {"role": "stylist", "staff_id": str(amal.id)})
    assert changed.json()["role"] == "stylist" and ask() == 403
    assert owner("DELETE", f"/dashboard/sign-ins/{account_id}").status_code == 204
    assert ask() == 401
    assert [e.action for e in db_session.query(AuditEntry).order_by(AuditEntry.id)] == ["sign_in.added", "sign_in.role", "sign_in.removed"]


def test_temporary_password_ends_sessions(client, owner):
    account_id = _add(owner).json()["id"]
    old = client.post("/auth/salon-admin/login", json={"email": "new@example.com", "password": PASSWORD}).json()["access_token"]
    assert owner("PUT", f"/dashboard/sign-ins/{account_id}/password", {"password": "another temporary"}).json()["must_change_password"]

    assert client.get("/dashboard/bookings", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    login = lambda password: client.post("/auth/salon-admin/login", json={"email": "new@example.com", "password": password}).status_code
    assert (login(PASSWORD), login("another temporary")) == (401, 200)


def test_owners_cannot_lock_themselves_out(owner):
    me = owner("GET", "/dashboard/sign-ins").json()[0]["id"]

    assert owner("DELETE", f"/dashboard/sign-ins/{me}").status_code == 409
    assert owner("PUT", f"/dashboard/sign-ins/{me}/role", {"role": "manager"}).status_code == 409


def test_archived_stylist_cannot_sign_in(client, owner, caller, amal):
    _add(owner, role="stylist", staff_id=str(amal.id))
    owner("PUT", f"/dashboard/staff/{amal.id}/archived", {"archived": True})

    assert client.post("/auth/salon-admin/login", json={"email": "new@example.com", "password": PASSWORD}).status_code == 403
    assert caller("stylist")("GET", "/dashboard/bookings").status_code == 403


def test_deleting_a_stylist_removes_their_sign_in(owner, amal, db_session):
    _add(owner, role="stylist", staff_id=str(amal.id))
    assert owner("DELETE", f"/dashboard/staff/{amal.id}").status_code == 204
    assert db_session.query(SalonAdmin).filter_by(role="stylist").count() == 0


@pytest.mark.parametrize("bad", [{"role": "stylist"}, {"role": "boss"}, {"password": "short"}, {"email": "x"}])
def test_bad_sign_in(owner, bad):
    assert owner("POST", "/dashboard/sign-ins", {"email": "a@example.com", "password": PASSWORD, "role": "manager", **bad}).status_code == 422


def test_other_salons_are_out_of_reach(client, owner, amal, db_session):
    account_id = _add(owner).json()["id"]
    other = Salon(slug="two", name="Two", category="unisex", address="2 Main St", city="Kandy")
    db_session.add(other)
    db_session.commit()
    headers = {"Authorization": f"Bearer {member_token(other, 'owner')}"}
    ask = lambda method, path, body=None: client.request(method, f"/dashboard/sign-ins{path}", json=body, headers=headers).status_code

    assert len(client.get("/dashboard/sign-ins", headers=headers).json()) == 1
    assert ask("DELETE", f"/{account_id}") == 404
    assert ask("PUT", f"/{account_id}/password", {"password": PASSWORD}) == 404
    assert ask("POST", "", {"email": "x@example.com", "password": PASSWORD, "role": "stylist", "staff_id": str(amal.id)}) == 422


def test_booking_emails_reach_the_right_people(owner, db_session, salon, amal, outbox, bookings):
    from app import booking_emails

    other = db_session.query(Staff).filter_by(name="Nadeesha").one()
    for email, role, staff_id in (("m@example.com", "manager", None), ("a@example.com", "stylist", amal.id), ("n@example.com", "stylist", other.id)):
        _add(owner, email, role, **({"staff_id": str(staff_id)} if staff_id else {}))
    booking_emails.booking_requested(db_session, db_session.get(Booking, bookings["mine"]))

    sent = str(outbox)
    assert "m@example.com" in sent and "a@example.com" in sent and "n@example.com" not in sent
