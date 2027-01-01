import base64
import json
import logging

import itsdangerous
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import two_step
from app.admin import SESSION_KEY
from app.auth.security import hash_password
from app.config import Settings, settings
from app.database import get_db
from app.main import create_app
from app.models import PlatformAdmin, Salon, SalonAdmin
from tests.conftest import platform_token

KEY = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
PANEL_SECRET = "panel-session-secret-only-used-by-the-tests"
OFF = {"enable_sqladmin": False, "sqladmin_allow_edits": False, "sqladmin_session_secret": "", "enable_api_docs": False}
VIEW_ONLY = {**OFF, "enable_sqladmin": True, "sqladmin_session_secret": PANEL_SECRET}
WITH_EDITS = {**VIEW_ONLY, "sqladmin_allow_edits": True}


@pytest.fixture()
def make_client(db_session, monkeypatch):
    engine = db_session.get_bind()
    monkeypatch.setattr("app.admin.engine", engine)
    monkeypatch.setattr("app.admin.SessionLocal", sessionmaker(bind=engine))

    def make(options):
        app = create_app(settings.model_copy(update=options))
        app.dependency_overrides[get_db] = lambda: db_session
        return TestClient(app, follow_redirects=False)

    return make


@pytest.fixture()
def records(db_session):
    salon = Salon(slug="glamour-lk", name="Glamour Salon", category="unisex", address="123 Galle Rd", city="Colombo")
    platform_admin = PlatformAdmin(
        email="team@example.com", password_hash=hash_password("adminpass"), two_step_secret=two_step.encrypt(KEY)
    )
    db_session.add_all([salon, platform_admin])
    db_session.commit()
    salon_admin = SalonAdmin(salon_id=salon.id, email="owner@example.com", password_hash=hash_password("ownerpass"))
    db_session.add(salon_admin)
    db_session.commit()
    return {"salon": salon, "platform-admin": platform_admin, "salon-admin": salon_admin}


def _sign_in(client, password="adminpass", code=None):
    """The panel's form has no field for the code, so it is typed straight after the password."""
    code = two_step.code_at(KEY, two_step.current_step()) if code is None else code
    return client.post("/admin/login", data={"username": "team@example.com", "password": password + code})


def _platform_headers():
    token = platform_token()
    return {"Authorization": f"Bearer {token}"}


def _session_cookie(content, secret):
    """The same format as Starlette's SessionMiddleware."""
    data = base64.b64encode(json.dumps(content).encode())
    return itsdangerous.TimestampSigner(secret).sign(data).decode()


def _is_sent_to_login(response):
    return response.status_code == 302 and response.headers["location"].endswith("/admin/login")


def test_everything_is_off_unless_asked_for():
    for name, value in OFF.items():
        assert Settings.model_fields[name].default == value


@pytest.mark.parametrize(
    "path", ["/admin", "/admin/", "/admin/login", "/admin/salon/list", "/docs", "/redoc", "/openapi.json"]
)
def test_panel_and_docs_are_missing_by_default(make_client, path):
    assert make_client(OFF).get(path).status_code == 404


def test_docs_can_be_enabled(make_client):
    client = make_client({**OFF, "enable_api_docs": True})
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


@pytest.mark.parametrize("options", [OFF, VIEW_ONLY, WITH_EDITS])
@pytest.mark.parametrize("path", ["/admin/salons", "/admin/leads"])
def test_api_routes_under_admin_always_work(make_client, options, path):
    client = make_client(options)
    assert client.get(path).status_code == 401
    response = client.get(path, headers=_platform_headers())
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("secret", ["", "too-short", settings.jwt_secret_key])
def test_panel_stays_off_without_its_own_strong_secret(make_client, caplog, secret):
    with caplog.at_level(logging.ERROR):
        client = make_client({**VIEW_ONLY, "sqladmin_session_secret": secret})
    assert client.get("/admin/login").status_code == 404
    assert client.get("/health").status_code == 200
    assert "SQLADMIN_SESSION_SECRET" in caplog.text


def test_panel_needs_a_sign_in(make_client, records):
    client = make_client(VIEW_ONLY)
    assert _is_sent_to_login(client.get("/admin/salon/list"))
    assert _sign_in(client, password="wrong").status_code == 400
    assert client.post("/admin/login", data={}).status_code == 400
    assert _is_sent_to_login(client.get("/admin/salon/list"))


def test_panel_needs_a_new_code_as_well(make_client, records, monkeypatch):
    monkeypatch.setattr(two_step, "current_step", lambda: 50_000_000)
    client = make_client(VIEW_ONLY)
    assert _sign_in(client, code="").status_code == 400
    assert _sign_in(client, code="000000").status_code == 400
    assert _sign_in(client).status_code == 302
    assert _sign_in(client).status_code == 400


def test_panel_is_closed_to_operators_without_two_step(make_client, records, db_session):
    records["platform-admin"].two_step_secret = None
    db_session.commit()
    client = make_client(VIEW_ONLY)
    assert _sign_in(client, code="").status_code == 400
    assert _sign_in(client).status_code == 400


def test_view_only_panel_shows_records(make_client, records):
    client = make_client(VIEW_ONLY)
    assert _sign_in(client).status_code == 302
    response = client.get("/admin/salon/list")
    assert response.status_code == 200
    assert "Glamour Salon" in response.text


def test_view_only_panel_refuses_every_change(make_client, records, db_session):
    client = make_client(VIEW_ONLY)
    _sign_in(client)
    for identity, record in records.items():
        assert client.get(f"/admin/{identity}/create").status_code == 403
        assert client.post(f"/admin/{identity}/create", data={}).status_code == 403
        assert client.get(f"/admin/{identity}/edit/{record.id}").status_code == 403
        assert client.post(f"/admin/{identity}/edit/{record.id}", data={"name": "Changed"}).status_code == 403
        assert client.delete(f"/admin/{identity}/delete?pks={record.id}").status_code == 403
    db_session.expire_all()
    assert db_session.query(Salon).one().name == "Glamour Salon"
    assert db_session.query(PlatformAdmin).count() == 1
    assert db_session.query(SalonAdmin).count() == 1


def test_changes_need_the_second_setting(make_client, records, db_session):
    client = make_client(WITH_EDITS)
    _sign_in(client)
    salon_admin = records["salon-admin"]
    assert client.delete(f"/admin/salon-admin/delete?pks={salon_admin.id}").status_code == 200
    assert db_session.query(SalonAdmin).count() == 0


@pytest.mark.parametrize("identity", ["platform-admin", "salon-admin"])
def test_accounts_cannot_be_created_even_with_changes_allowed(make_client, records, identity):
    client = make_client(WITH_EDITS)
    _sign_in(client)
    assert client.get(f"/admin/{identity}/create").status_code == 403


@pytest.mark.parametrize("identity", ["platform-admin", "salon-admin"])
def test_password_hashes_are_never_shown(make_client, records, identity):
    client = make_client(VIEW_ONLY)
    _sign_in(client)
    record = records[identity]
    for path in (f"details/{record.id}", "list", "export/csv"):
        response = client.get(f"/admin/{identity}/{path}")
        assert response.status_code == 200
        assert record.email in response.text
        assert "$2b$" not in response.text
        assert "password_hash" not in response.text
        assert "two_step_secret" not in response.text and "recovery_codes" not in response.text


def test_session_does_not_contain_an_api_token(make_client, records):
    client = make_client(VIEW_ONLY)
    _sign_in(client)
    content = json.loads(base64.b64decode(client.cookies["session"].split(".")[0]))
    assert list(content) == [SESSION_KEY]


@pytest.mark.parametrize("secret", [settings.jwt_secret_key, PANEL_SECRET])
def test_api_token_is_not_a_panel_session(make_client, records, secret):
    token = platform_token()
    client = make_client(VIEW_ONLY)
    assert _is_sent_to_login(client.get("/admin/salon/list", headers={"Authorization": f"Bearer {token}"}))
    client.cookies.set("session", _session_cookie({"token": token}, secret))
    assert _is_sent_to_login(client.get("/admin/salon/list"))


def test_session_signed_with_the_token_key_is_refused(make_client, records):
    client = make_client(VIEW_ONLY)
    client.cookies.set("session", _session_cookie({SESSION_KEY: 9999999999}, settings.jwt_secret_key))
    assert _is_sent_to_login(client.get("/admin/salon/list"))


def test_panel_session_expires(make_client, records):
    client = make_client({**VIEW_ONLY, "access_token_expire_minutes": 0})
    assert _sign_in(client).status_code == 302
    assert _is_sent_to_login(client.get("/admin/salon/list"))


def test_sign_out_ends_the_session(make_client, records):
    client = make_client(VIEW_ONLY)
    _sign_in(client)
    client.get("/admin/logout")
    assert _is_sent_to_login(client.get("/admin/salon/list"))
