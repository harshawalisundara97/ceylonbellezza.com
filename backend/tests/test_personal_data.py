"""CBZ-069: copies of someone's data, and nothing personal left after erasing it."""

import csv
import io
import json
import re
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

import pytest

from app.booking_link import token_for
from app.database import Base
from app.models import (
    AuditEntry, Booking, Client, ClientRecord, Expense, Payment, Product, Review, Sale, SaleLine, Salon, SalonAdmin, SalonLead, Service,
    Staff, StaffAvailability, client_favourites,
)
from tests.conftest import member_token, owner_token, platform_token

NOW = datetime.now(timezone.utc)
JANE = "jane@example.com"


def _make(db, slug):
    salon = Salon(slug=slug, name=f"Salon {slug}", category="unisex", address="1 Main St", city="Colombo")
    db.add(salon)
    db.flush()
    service = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    db.add(service)
    db.flush()
    staff = Staff(salon_id=salon.id, name="Amal", bio="", services=[service])
    db.add(staff)
    db.flush()
    db.add(StaffAvailability(staff_id=staff.id, day_of_week=0, start_time="09:00", end_time="17:00"))
    db.commit()
    return salon


@pytest.fixture()
def one(db_session):
    return _make(db_session, "one")


@pytest.fixture()
def two(db_session):
    return _make(db_session, "two")


@pytest.fixture()
def visit(db_session):
    """A completed visit with a review and a receipt."""

    def _visit(salon, email=JANE, name="Jane Zoysa", phone="0779998887", days=-3, status="completed"):
        start = NOW + timedelta(days=days)
        booking = Booking(
            salon_id=salon.id, service_id=db_session.query(Service).filter_by(salon_id=salon.id, name="Cut").one().id, customer_name=name,
            customer_phone=phone, customer_email=email, gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30),
            price=1000, status=status,
        )
        db_session.add(booking)
        db_session.flush()
        if status == "completed":
            number = db_session.query(Sale).filter_by(salon_id=salon.id).count() + 1
            sale = Sale(salon_id=salon.id, booking_id=booking.id, number=number, customer_name=name, subtotal=1000, discount=0, total=1000)
            db_session.add_all([sale, Review(booking_id=booking.id, salon_id=salon.id, author=name.split()[0], rating=5, comment=f"I am {name}")])
            db_session.flush()
            db_session.add(SaleLine(sale_id=sale.id, position=0, kind="service", name="Cut", quantity=1, unit_price=1000, amount=1000))
            db_session.add(Payment(salon_id=salon.id, sale_id=sale.id, kind="payment", method="cash", amount=1000))
        db_session.commit()
        return booking

    return _visit


@pytest.fixture()
def me(client, outbox):
    client.post("/client/sign-in-link", json={"email": JANE})
    link = re.search(r"/account#([\w.-]+)", outbox[-1]["text"]).group(1)
    headers = {"Authorization": f"Bearer {client.post('/client/sign-in', json={'token': link}).json()['access_token']}"}
    return lambda method, path: client.request(method, f"/client{path}", headers=headers)


@pytest.fixture()
def owner(client):
    def _owner(salon):
        headers = {"Authorization": f"Bearer {owner_token(salon)}"}
        return lambda method, path, body=None: client.request(method, f"/dashboard{path}", headers=headers, json=body)

    return _owner


def _anywhere(db, *words) -> list[str]:
    """The tables that hold any of these words, in any column."""
    db.expire_all()
    found = []
    for table in Base.metadata.sorted_tables:
        text = json.dumps([list(row) for row in db.execute(table.select())], default=str).lower()
        found += [f"{table.name}: {word}" for word in words if word.lower() in text]
    return found


def test_client_erases_everything_everywhere(client, db_session, one, two, visit, me, owner):
    first, second = visit(one), visit(two, email="Jane@Example.com")
    visit(one, email="nimal@example.com", name="Nimal Perera", phone="0711111111")
    record = next(c for c in owner(one)("GET", "/clients").json()["clients"] if c["email"] == JANE)
    owner(one)("PUT", f"/clients/{record['id']}/notes", {"notes": "Zoysa likes tea"})
    owner(two)("GET", "/clients")
    me("PUT", "/favourites/one")
    before = owner(one)("GET", "/reports", None).json()["taken"]

    assert _anywhere(db_session, "zoysa", JANE, "9998887")
    assert me("DELETE", "/me").status_code == 204

    assert _anywhere(db_session, "zoysa", JANE, "9998887") == []
    assert db_session.query(Client).count() == 0
    assert db_session.query(Booking).count() == 3 and db_session.query(Payment).count() == 3  # the salons' figures stay
    assert owner(one)("GET", "/reports", None).json()["taken"] == before
    assert _anywhere(db_session, "nimal")  # nobody else's
    assert me("GET", "/me").status_code == 401
    for booking in (first, second):
        assert client.get("/booking", headers={"X-Booking-Token": token_for(booking.id)}).status_code == 404
    log = db_session.query(AuditEntry).filter_by(action="client.erased").all()
    assert {entry.salon_id for entry in log} == {one.id, two.id} and {entry.actor_email for entry in log} == {""}


def test_erased_visits_do_not_come_back_as_a_client(db_session, one, visit, me, owner):
    visit(one)
    visit(one, days=-8)
    me("DELETE", "/me")
    assert owner(one)("GET", "/clients").json() == {"clients": [], "total": 0}
    assert db_session.query(ClientRecord).count() == 0


def test_merged_address_of_someone_else_stays(db_session, one, visit, me, owner):
    visit(one)
    visit(one, email="nimal@example.com", name="Nimal Perera", phone="0711111111", days=-9)
    call = owner(one)
    jane, nimal = (next(c["id"] for c in call("GET", "/clients").json()["clients"] if c["email"] == e) for e in (JANE, "nimal@example.com"))
    assert call("POST", f"/clients/{jane}/merge", {"other_id": nimal}).status_code == 200
    me("DELETE", "/me")
    assert [c["name"] for c in call("GET", "/clients").json()["clients"]] == ["Nimal Perera"]
    assert _anywhere(db_session, "zoysa", JANE, "9998887") == []


@pytest.mark.parametrize("status", ["pending", "confirmed"])
def test_not_before_an_upcoming_visit(db_session, one, visit, me, owner, status):
    visit(one)
    visit(one, days=2, status=status)
    assert me("DELETE", "/me").status_code == 409
    record = owner(one)("GET", "/clients").json()["clients"][0]
    assert owner(one)("DELETE", f"/clients/{record['id']}").status_code == 409
    assert db_session.query(Booking).filter_by(customer_email=JANE).count() == 2
    assert db_session.query(AuditEntry).filter_by(action="client.erased").count() == 0


def test_client_copy_has_their_own_visits_only(one, visit, me):
    visit(one)
    visit(one, email="nimal@example.com", name="Nimal Perera")
    me("PUT", "/favourites/one")
    copy = me("GET", "/export").json()
    assert copy["email"] == JANE and copy["favourite_salons"] == ["Salon one"]
    (booking,) = copy["bookings"]
    assert (booking["name"], booking["phone"], booking["salon"]) == ("Jane Zoysa", "0779998887", "Salon one")
    assert booking["review"]["comment"] == "I am Jane Zoysa"


def test_salon_copies_and_erases_its_own_client_only(client, db_session, one, two, visit, owner):
    visit(one)
    visit(two)
    record = owner(one)("GET", "/clients").json()["clients"][0]
    owner(two)("GET", "/clients")
    assert owner(two)("GET", f"/clients/{record['id']}/export").status_code == 404
    assert owner(two)("DELETE", f"/clients/{record['id']}").status_code == 404
    manager = {"Authorization": f"Bearer {member_token(one, 'manager')}"}
    assert client.delete(f"/dashboard/clients/{record['id']}", headers=manager).status_code == 403

    copy = owner(one)("GET", f"/clients/{record['id']}/export").json()
    assert copy["email"] == JANE and len(copy["bookings"]) == 1
    assert owner(one)("DELETE", f"/clients/{record['id']}").status_code == 204
    assert owner(one)("GET", "/clients").json()["total"] == 0
    assert owner(two)("GET", "/clients").json()["total"] == 1


def test_salon_copy(client, db_session, one, two, visit, owner):
    visit(one, name="=HYPERLINK(1)")
    visit(two, name="Other Person", email="other@example.com")
    owner(one)("GET", "/clients")
    answer = owner(one)("GET", "/salon/export")
    archive = zipfile.ZipFile(io.BytesIO(answer.content))
    files = {name: archive.read(name).decode("utf-8-sig") for name in archive.namelist()}
    assert {"salons.csv", "bookings.csv", "client_records.csv", "sales.csv", "sale_lines.csv", "payments.csv", "staff_services.csv"} <= set(files)
    (booking,) = csv.DictReader(io.StringIO(files["bookings.csv"]))
    assert booking["customer_name"] == "'=HYPERLINK(1)" and booking["customer_email"] == JANE
    everything = "".join(files.values())
    assert "password" not in everything and "Other Person" not in everything and str(two.id) not in everything


def test_salon_is_erased_completely(client, db_session, one, two, visit, me, owner):
    visit(one)
    visit(two)
    owner(one)("GET", "/clients")
    owner(one)("POST", "/services", {"name": "Zed", "description": "", "category": "hair", "price": 5, "duration_minutes": 15})
    me("PUT", "/favourites/one")
    admin = db_session.query(SalonAdmin).filter_by(salon_id=one.id).first()
    db_session.add_all([
        Expense(salon_id=one.id, day=NOW.date(), category="rent", amount=5), Product(salon_id=one.id, name="Wax", price=5),
        SalonLead(contact_name="Owner One", contact_phone="0770000000", contact_email=admin.email.upper()),
    ])
    db_session.commit()
    salon_id, email = one.id, admin.email
    headers = {"Authorization": f"Bearer {platform_token()}"}
    erase = lambda name: client.post(f"/admin/salons/{salon_id}/erase", json={"name": name}, headers=headers).status_code

    assert erase("Salon one") == 409  # still open
    client.patch(f"/admin/salons/{salon_id}/status", json={"status": "suspended"}, headers=headers)
    assert erase("Salon two") == 422
    coming = visit(one, days=2, status="confirmed")
    assert erase("Salon one") == 409
    coming.status = "cancelled"
    db_session.commit()
    assert erase("Salon one") == 204

    left = _anywhere(db_session, str(salon_id), email)
    assert left == [f"audit_log: {salon_id}"]
    assert db_session.query(AuditEntry).filter_by(action="salon.erased").one().target == "Salon one"
    assert db_session.query(Booking).one().salon_id == two.id and db_session.query(client_favourites).count() == 0
    assert erase("Salon one") == 404


def test_only_operators_erase_salons(client, one):
    for token in (owner_token(one), None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        assert client.post(f"/admin/salons/{uuid.uuid4()}/erase", json={"name": "x"}, headers=headers).status_code in (401, 403)
