"""CBZ-024: one entry for each sensitive change, saved together with it."""

from datetime import datetime, timedelta, timezone

import pytest

from app.main import app
from app.models import AuditEntry, Booking, Salon, SalonAdmin, SalonLead, Service
from tests.conftest import owner_token, platform_token

SERVICE = {"name": "Cut", "description": "", "category": "hair", "price": 1000, "duration_minutes": 30}


@pytest.fixture(autouse=True)
def no_map_lookup(monkeypatch):
    monkeypatch.setattr("app.onboarding.geocode_address", lambda *a: None)


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="salon-1", name="Salon One", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


@pytest.fixture()
def owner(client, salon):
    return lambda method, path, body=None: client.request(
        method, f"/dashboard{path}", json=body, headers={"Authorization": f"Bearer {owner_token(salon)}"}
    )


@pytest.fixture()
def operator(client):
    return lambda method, path, body=None: client.request(
        method, path, json=body, headers={"Authorization": f"Bearer {platform_token()}"}
    )


def _actions(db_session):
    return [entry.action for entry in db_session.query(AuditEntry).order_by(AuditEntry.id)]


def test_owner_actions(owner, db_session, salon):
    service_id = owner("POST", "/services", SERVICE).json()["id"]
    owner("PATCH", f"/services/{service_id}", {**SERVICE, "price": 1500})
    staff_id = owner("POST", "/staff", {"name": "Aruni"}).json()["id"]
    owner("PATCH", f"/staff/{staff_id}", {"name": "Aruni", "service_ids": []})
    day = {"day_of_week": 0, "start_time": "09:00", "end_time": "17:00"}
    hours_id = owner("POST", f"/staff/{staff_id}/availability", day).json()["id"]
    owner("DELETE", f"/staff/{staff_id}/availability/{hours_id}")
    owner("PUT", "/hours", {"days": [day]})
    owner("PUT", "/content/about_us", {"value": "Hello"})
    item_id = owner("POST", "/gallery", {"image_url": "/a.jpg", "caption": "Look"}).json()["id"]
    owner("DELETE", f"/gallery/{item_id}")
    owner("DELETE", f"/staff/{staff_id}")
    owner("DELETE", f"/services/{service_id}")

    assert _actions(db_session) == [
        "service.created", "service.changed", "staff.created", "staff.changed", "staff.hours_changed", "staff.hours_changed",
        "hours.changed", "content.changed", "gallery.added", "gallery.deleted", "staff.deleted", "service.deleted",
    ]
    entries = db_session.query(AuditEntry).order_by(AuditEntry.id).all()
    assert {e.salon_id for e in entries} == {salon.id}
    assert {e.actor_email for e in entries} == {db_session.query(SalonAdmin).one().email}
    assert [float(v) for v in entries[1].changes["price"]] == [1000, 1500] and list(entries[1].changes) == ["price"]
    assert entries[3].changes == {"services": ["Cut", ""]}


def test_booking_entry_names_no_client(owner, db_session, salon):
    owner("POST", "/services", SERVICE)
    start = datetime.now(timezone.utc) + timedelta(days=1)
    booking = Booking(
        salon_id=salon.id, service_id=db_session.query(Service).one().id, customer_name="Jane Doe", customer_phone="0771234567",
        customer_email="jane@example.com", gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000,
    )
    db_session.add(booking)
    db_session.commit()
    owner("PATCH", f"/bookings/{booking.id}", {"status": "confirmed"})
    owner("PATCH", f"/bookings/{booking.id}", {"status": "confirmed"})  # no change, no entry

    entry = db_session.query(AuditEntry).filter(AuditEntry.action == "booking.status").one()
    assert (entry.target, entry.changes) == (booking.reference, {"status": ["pending", "confirmed"]})


def test_operator_actions(operator, db_session, salon):
    details = {"name": "New", "category": "unisex", "address": "A", "city": "Kandy"}
    operator("POST", "/admin/salons", {**details, "slug": "a", "admin_email": "a@example.com", "admin_password": "a-long-password"})
    operator("PATCH", f"/admin/salons/{salon.id}/status", {"status": "suspended"})
    operator("PATCH", f"/admin/salons/{salon.id}/modules", {"gallery": True, "booking": False, "contact_form": True})
    leads = [SalonLead(contact_name="N", contact_phone="0771234567", contact_email=f"{n}@example.com") for n in "xy"]
    db_session.add_all(leads)
    db_session.commit()
    operator("POST", f"/admin/leads/{leads[0].id}/approve", {**details, "slug": "b"})
    operator("PATCH", f"/admin/leads/{leads[1].id}/status", {"status": "rejected"})

    assert _actions(db_session) == [
        "salon.created", "salon.status", "salon.features", "partner_request.approved", "partner_request.declined",
    ]
    entries = operator("GET", "/admin/audit").json()
    assert entries[-2]["changes"] == {"status": ["active", "suspended"]} and entries[-2]["salon_name"] == "Salon One"
    assert entries[-3]["changes"] == {"booking": ["True", "False"]}
    page = operator("GET", f"/admin/audit?limit=2&before={entries[1]['id']}").json()
    assert [e["id"] for e in page] == [e["id"] for e in entries[2:4]]


def test_refused_changes_leave_no_entry(owner, db_session):
    owner("POST", "/services", {**SERVICE, "price": -1})
    owner("DELETE", "/services/00000000-0000-0000-0000-000000000000")

    assert _actions(db_session) == []


def test_only_operators_can_read_and_nobody_can_change(client, salon, operator):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}

    assert client.get("/admin/audit").status_code == client.get("/admin/audit", headers=headers).status_code == 401
    methods = {method for path, found in app.openapi()["paths"].items() if path.startswith("/admin/audit") for method in found}
    assert methods == {"get"}
