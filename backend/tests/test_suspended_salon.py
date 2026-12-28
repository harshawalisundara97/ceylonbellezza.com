"""CBZ-021: suspending a salon locks its owner out at once; reactivating lets them back in."""

import pytest

from app.auth.security import create_access_token, hash_password
from app.models import PlatformAdmin, Salon, SalonAdmin

LOGIN = {"email": "owner@example.com", "password": "secret123"}


@pytest.fixture()
def world(client, db_session):
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    operator = PlatformAdmin(email="team@example.com", password_hash="x")
    db_session.add_all([salon, operator])
    db_session.commit()
    db_session.add(SalonAdmin(salon_id=salon.id, email=LOGIN["email"], password_hash=hash_password(LOGIN["password"])))
    db_session.commit()
    platform = {"Authorization": f"Bearer {create_access_token({'sub': str(operator.id), 'role': 'platform_admin'})}"}

    def set_status(value):
        response = client.patch(f"/admin/salons/{salon.id}/status", json={"status": value}, headers=platform)
        assert response.status_code == 200

    return set_status


def test_live_session_stops_and_resumes(client, world):
    token = client.post("/auth/salon-admin/login", json=LOGIN).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/dashboard/bookings", headers=headers).status_code == 200

    world("suspended")
    for path in ("bookings", "services", "staff", "gallery", "content", "hours"):
        assert client.get(f"/dashboard/{path}", headers=headers).status_code == 403

    world("active")
    assert client.get("/dashboard/bookings", headers=headers).status_code == 200


def test_sign_in_is_refused_with_a_reason_only_for_the_right_password(client, world):
    world("suspended")

    right = client.post("/auth/salon-admin/login", json=LOGIN)
    wrong = client.post("/auth/salon-admin/login", json={**LOGIN, "password": "nope"})

    assert right.status_code == 403 and "suspended" in right.json()["detail"]
    assert wrong.status_code == 401 and "suspended" not in wrong.json()["detail"]
