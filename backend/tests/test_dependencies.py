import uuid

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_platform_admin, get_current_salon_admin
from app.auth.security import create_access_token
from app.database import get_db
from app.models import PlatformAdmin, Salon, SalonAdmin
from tests.conftest import owner_token, platform_token

test_app = FastAPI()


@test_app.get("/platform-only")
def platform_only(admin=Depends(get_current_platform_admin)):
    return {"id": admin["id"]}


@test_app.get("/salon-only")
def salon_only(admin=Depends(get_current_salon_admin)):
    return {"id": admin["id"], "salon_id": admin["salon_id"]}


client = TestClient(test_app)


@pytest.fixture(autouse=True)
def database(db_session, monkeypatch):
    monkeypatch.setitem(test_app.dependency_overrides, get_db, lambda: db_session)


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="salon-9", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


def test_platform_admin_dependency_accepts_platform_token(db_session):
    response = client.get("/platform-only", headers={"Authorization": f"Bearer {platform_token()}"})
    assert response.status_code == 200
    assert response.json() == {"id": str(db_session.query(PlatformAdmin).one().id)}


def test_platform_admin_dependency_rejects_salon_token(salon):
    response = client.get("/platform-only", headers={"Authorization": f"Bearer {owner_token(salon)}"})
    assert response.status_code == 401


def test_salon_admin_dependency_accepts_salon_token(db_session, salon):
    response = client.get("/salon-only", headers={"Authorization": f"Bearer {owner_token(salon)}"})
    assert response.status_code == 200
    assert response.json() == {"id": str(db_session.query(SalonAdmin).one().id), "salon_id": str(salon.id)}


@pytest.mark.parametrize("missing", ["sv", "since", "role", None])
def test_token_without_an_account_or_version_is_refused(missing):
    claims = {"sub": str(uuid.uuid4()), "role": "platform_admin", "sv": 1, "since": 0}
    claims.pop(missing, None)
    response = client.get("/platform-only", headers={"Authorization": f"Bearer {create_access_token(claims)}"})
    assert response.status_code == 401


def test_missing_token_rejected():
    response = client.get("/salon-only")
    assert response.status_code == 401
