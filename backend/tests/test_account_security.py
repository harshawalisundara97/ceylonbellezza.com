"""CBZ-017, 018, 023: passwords can be changed and reset, and the server can end sessions."""

import itertools
import re
from datetime import datetime, timedelta, timezone

import pytest

from app import two_step
from app.auth.dependencies import SESSION_LIMIT, session_token
from app.auth.security import create_access_token, decode_access_token, hash_password
from app.models import PlatformAdmin, Salon, SalonAdmin

KEY = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
EMAIL, OLD, NEW = "owner@example.com", "the-old-password", "a-brand-new-password"
KINDS = {"salon": ("/auth/salon-admin/login", "/dashboard/services"), "platform": ("/auth/platform-admin/login", "/admin/leads")}


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    # Each look at the clock is 30 seconds later, so every sign-in has a new code.
    monkeypatch.setattr(two_step, "current_step", itertools.count(50_000_000).__next__)
    monkeypatch.setattr("app.routers.auth.FORGOT_MIN_SECONDS", 0)


@pytest.fixture()
def accounts(client, db_session):
    salon = Salon(slug="salon-1", name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    rows = {
        "salon": SalonAdmin(salon_id=salon.id, email=EMAIL, password_hash=hash_password(OLD)),
        "platform": PlatformAdmin(email=EMAIL, password_hash=hash_password(OLD), two_step_secret=two_step.encrypt(KEY)),
    }
    db_session.add_all(rows.values())
    db_session.commit()
    return rows


def _login(client, kind, password, email=EMAIL):
    response = client.post(KINDS[kind][0], json={"email": email, "password": password})
    if response.status_code != 200 or not response.json().get("code_token"):
        return response
    code = two_step.code_at(KEY, two_step.current_step())
    return client.post("/auth/platform-admin/code", json={"code_token": response.json()["code_token"], "code": code})


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _works(client, kind, token):
    return client.get(KINDS[kind][1], headers=_auth(token)).status_code


def _change(client, token, current=OLD, new=NEW):
    return client.post("/auth/password", json={"current_password": current, "new_password": new}, headers=_auth(token))


def _ask_for_link(client, outbox, kind="salon", email=EMAIL):
    outbox.clear()
    response = client.post("/auth/forgot-password", json={"account": kind, "email": email})
    links = [re.search(r"/reset-password#(\S+)", message["text"]).group(1) for message in outbox]
    return response, links


def _reset(client, token, new=NEW):
    return client.post("/auth/reset-password", json={"token": token, "new_password": new})


@pytest.mark.parametrize("kind", KINDS)
def test_changing_the_password_ends_other_sessions(client, accounts, kind):
    here, elsewhere = (_login(client, kind, OLD).json()["access_token"] for _ in range(2))

    changed = _change(client, here)

    assert changed.status_code == 200
    assert _works(client, kind, changed.json()["access_token"]) == 200
    assert _works(client, kind, here) == _works(client, kind, elsewhere) == 401
    assert _login(client, kind, OLD).status_code == 401
    assert _login(client, kind, NEW).status_code == 200


@pytest.mark.parametrize("current, new", [("wrong", NEW), (OLD, "too-short"), (OLD, "é" * 40), (OLD, OLD)])
def test_bad_password_changes_are_refused(client, accounts, current, new):
    token = _login(client, "salon", OLD).json()["access_token"]

    assert _change(client, token, current, new).status_code == 422
    assert _works(client, "salon", token) == 200


def test_temporary_password_only_allows_changing_it(client, accounts, db_session):
    accounts["salon"].must_change_password = True
    db_session.commit()
    login = _login(client, "salon", OLD).json()

    assert login["must_change_password"] is True
    assert _works(client, "salon", login["access_token"]) == 428
    changed = _change(client, login["access_token"]).json()
    assert changed["must_change_password"] is False
    assert _works(client, "salon", changed["access_token"]) == 200


def test_owner_created_by_an_operator_must_choose_a_password(client, accounts, monkeypatch):
    monkeypatch.setattr("app.onboarding.geocode_address", lambda *a: None)
    token = _login(client, "platform", OLD).json()["access_token"]
    details = {"slug": "s-2", "name": "S", "category": "unisex", "address": "A", "city": "C"}
    client.post(
        "/admin/salons", json={**details, "admin_email": "new@example.com", "admin_password": OLD}, headers=_auth(token)
    )

    assert _login(client, "salon", OLD, "new@example.com").json()["must_change_password"] is True


@pytest.mark.parametrize("kind", KINDS)
def test_reset_link_works_once_and_ends_sessions(client, accounts, outbox, kind):
    session = _login(client, kind, OLD).json()["access_token"]
    _, (link,) = _ask_for_link(client, outbox, kind, " OWNER@example.com")
    _, (second_link,) = _ask_for_link(client, outbox, kind)

    assert _reset(client, link).json() == {"account": kind}
    assert _reset(client, link, "yet-another-password").status_code == 400
    assert _reset(client, second_link, "yet-another-password").status_code == 400
    assert _works(client, kind, session) == 401
    assert _login(client, kind, NEW).status_code == 200
    other = "platform" if kind == "salon" else "salon"
    assert _login(client, other, OLD).status_code == 200  # the other account with this email is untouched


def test_unknown_email_gets_the_same_answer(client, accounts, outbox):
    known, links = _ask_for_link(client, outbox)
    unknown, no_links = _ask_for_link(client, outbox, email="nobody@example.com")

    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert len(links) == 1 and no_links == []


def test_expired_or_wrong_kinds_of_token_cannot_reset(client, accounts):
    admin = accounts["salon"]
    claims = {"sub": str(admin.id), "sv": 1, "use": "reset-password", "account": "salon"}

    assert _reset(client, create_access_token(claims, lifetime=timedelta(seconds=-1))).status_code == 400
    assert _reset(client, session_token(admin)).status_code == 400
    assert _reset(client, "nonsense").status_code == 400
    assert _login(client, "salon", OLD).status_code == 200


def test_reset_link_is_not_a_session(client, accounts, outbox):
    _, (link,) = _ask_for_link(client, outbox)

    assert _works(client, "salon", link) == 401


def test_reset_emails_to_one_address_are_limited(client, accounts, outbox):
    codes = [_ask_for_link(client, outbox)[0].status_code for _ in range(6)]

    assert codes == [202] * 5 + [429]


def test_signing_out_everywhere(client, accounts):
    here, elsewhere = (_login(client, "salon", OLD).json()["access_token"] for _ in range(2))

    assert client.post("/auth/end-sessions", headers=_auth(here)).status_code == 204
    assert _works(client, "salon", here) == _works(client, "salon", elsewhere) == 401


def test_renewal_keeps_the_original_sign_in_time(client, accounts):
    since = datetime.now(timezone.utc) - SESSION_LIMIT + timedelta(minutes=10)
    renewed = client.post("/auth/refresh", headers=_auth(session_token(accounts["salon"], since)))

    claims = decode_access_token(renewed.json()["access_token"])
    assert claims["since"] == int(since.timestamp())
    assert datetime.fromtimestamp(claims["exp"], timezone.utc) <= since + SESSION_LIMIT


def test_session_cannot_outlive_the_limit(client, accounts):
    too_old = datetime.now(timezone.utc) - SESSION_LIMIT - timedelta(seconds=1)

    assert client.post("/auth/refresh", headers=_auth(session_token(accounts["salon"], too_old))).status_code == 401
