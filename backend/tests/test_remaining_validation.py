"""CBZ-025 and CBZ-026: bad values get a clear 422, and approving a request is all or nothing."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Salon, SalonAdmin, SalonLead
from tests.conftest import owner_token, platform_token, TestSessionLocal

LEAD = {"contact_name": "Nimal", "contact_phone": "0771234567", "contact_email": "nimal@example.com", "message": "Hi"}
DETAILS = {"slug": "new-salon", "name": "New", "category": "unisex", "address": "1 Main St", "city": "Kandy"}
OWNER = {"admin_email": "owner@example.com", "admin_password": "a-long-password"}


@pytest.fixture(autouse=True)
def no_map_lookup(monkeypatch):
    monkeypatch.setattr("app.onboarding.geocode_address", lambda *a: None)


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


@pytest.fixture()
def lead(db_session):
    lead = SalonLead(**LEAD)
    db_session.add(lead)
    db_session.commit()
    return lead


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("bad", [
    {"contact_name": " "}, {"contact_name": "x" * 151}, {"contact_phone": "call me"}, {"contact_email": "nope"},
    {"message": "x" * 2001}, {"message": "a\x00b"},
])
def test_partner_request(client, db_session, bad):
    assert client.post("/leads", json={**LEAD, **bad}).status_code == 422


@pytest.mark.parametrize("bad", [
    {"slug": "Has Spaces"}, {"slug": "../admin"}, {"slug": "a--b"}, {"slug": ""}, {"slug": "x" * 121}, {"name": ""},
    {"category": "pets"}, {"address": "x" * 301}, {"city": " "}, {"latitude": 91}, {"longitude": -181},
])
def test_salon_details(client, lead, bad):
    headers = _bearer(platform_token())

    assert client.post("/admin/salons", json={**DETAILS, **OWNER, **bad}, headers=headers).status_code == 422
    assert client.post(f"/admin/leads/{lead.id}/approve", json={**DETAILS, **bad}, headers=headers).status_code == 422


@pytest.mark.parametrize("bad", [{"admin_email": "nope"}, {"admin_password": "short"}])
def test_new_owner(client, db_session, bad):
    headers = _bearer(platform_token())

    assert client.post("/admin/salons", json={**DETAILS, **OWNER, **bad}, headers=headers).status_code == 422


@pytest.mark.parametrize("link", [
    "", "photo.jpg", "http://example.com/a.jpg", "javascript:alert(1)", "data:image/png;base64,AAAA", "//example.com/a.jpg",
    "/\\example.com/a.jpg", "https://", "https://example.com/a b.jpg", "https://example.com/" + "x" * 500,
])
def test_image_links(client, salon, link):
    headers = _bearer(owner_token(salon))

    assert client.post("/dashboard/gallery", json={"image_url": link}, headers=headers).status_code == 422
    assert client.post("/dashboard/staff", json={"name": "N", "photo_url": link}, headers=headers).status_code == 422


@pytest.mark.parametrize("link", ["https://example.com/a.jpg?w=100", "/images/stock/a.jpg"])
def test_good_image_links(client, salon, link):
    headers = _bearer(owner_token(salon))

    assert client.post("/dashboard/gallery", json={"image_url": link}, headers=headers).status_code == 201


@pytest.mark.parametrize("key, value", [("anything", "x"), ("about_us", "x" * 5001), ("about_us", "a\x00b")])
def test_page_content(client, salon, key, value):
    response = client.put(f"/dashboard/content/{key}", json={"value": value}, headers=_bearer(owner_token(salon)))

    assert response.status_code == 422


def test_failed_approval_leaves_nothing_behind(client, lead, db_session, monkeypatch):
    def fail(password):
        raise RuntimeError("stopped halfway")

    headers = _bearer(platform_token())
    monkeypatch.setattr("app.onboarding.hash_password", fail)
    with pytest.raises(RuntimeError):
        client.post(f"/admin/leads/{lead.id}/approve", json=DETAILS, headers=headers)

    db_session.rollback()
    assert db_session.query(Salon).count() == 0
    assert db_session.query(SalonLead).one().status == "pending"


def test_owner_email_in_use_changes_nothing(client, lead, salon, db_session):
    db_session.add(SalonAdmin(salon_id=salon.id, email=LEAD["contact_email"], password_hash="x"))
    db_session.commit()

    response = client.post(f"/admin/leads/{lead.id}/approve", json=DETAILS, headers=_bearer(platform_token()))

    assert response.status_code == 409 and "email" in response.json()["detail"]
    assert db_session.query(Salon).count() == 1
    assert db_session.query(SalonLead).one().status == "pending"


def test_two_operators_approving_at_once(client, lead, db_session):
    def own_session():
        with TestSessionLocal() as session:
            yield session

    headers, lead_id = _bearer(platform_token()), lead.id
    db_session.commit()
    app.dependency_overrides[get_db] = own_session

    def approve(slug):
        return TestClient(app).post(f"/admin/leads/{lead_id}/approve", json={**DETAILS, "slug": slug}, headers=headers)

    with ThreadPoolExecutor(2) as pool:
        codes = sorted(r.status_code for r in pool.map(approve, ["first", "second"]))

    assert codes == [200, 409]
    assert db_session.query(Salon).count() == 1
