"""CBZ-078: operators need a code from an authenticator app as well as their password."""

import getpass
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app import two_step
from app.auth.dependencies import session_token
from app.auth.security import hash_password
from app.config import settings
from app.models import AuditEntry, PlatformAdmin, RateLimit, Salon, SalonAdmin
from scripts import reset_two_step
from tests.conftest import TestSessionLocal

EMAIL, PASSWORD = "team@example.com", "the-right-password"
NOW = 50_000_000  # a time step


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Time stands still, unless a test moves it."""
    steps = {"now": NOW}
    monkeypatch.setattr(two_step, "current_step", lambda: steps["now"])
    return steps


@pytest.fixture()
def operator(client, db_session):
    admin = PlatformAdmin(email=EMAIL, password_hash=hash_password(PASSWORD))
    db_session.add(admin)
    db_session.commit()
    return admin


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _password(client):
    return client.post("/auth/platform-admin/login", json={"email": EMAIL, "password": PASSWORD}).json()


def _code(client, code, code_token=None):
    code_token = code_token or _password(client)["code_token"]
    return client.post("/auth/platform-admin/code", json={"code_token": code_token, "code": code})


def _console(client, token):
    return client.get("/admin/leads", headers=_auth(token)).status_code


def _start(client, token):
    return client.post("/auth/two-step/start", headers=_auth(token))


@pytest.fixture()
def protected(client, operator, clock):
    """Two-step sign-in is on. Its first code was used a while ago."""
    token = _password(client)["access_token"]
    started = _start(client, token).json()
    body = {"setup_token": started["setup_token"], "code": two_step.code_at(started["key"], NOW)}
    confirmed = client.post("/auth/two-step/confirm", json=body, headers=_auth(token))
    assert confirmed.status_code == 200
    clock["now"] += 10
    return {"key": started["key"], "before": token, **confirmed.json()}


@pytest.mark.parametrize("seconds, code", [(59, "287082"), (1111111109, "081804"), (2000000000, "279037")])
def test_codes_match_the_standard(seconds, code):
    """The examples of RFC 6238, which authenticator apps follow."""
    assert two_step.code_at("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", seconds // 30) == code


def test_without_it_an_operator_can_only_set_it_up(client, operator):
    login = _password(client)

    assert login["must_set_up_two_step"] is True
    assert _console(client, login["access_token"]) == 428
    assert client.get("/auth/two-step", headers=_auth(login["access_token"])).json() == {"on": False, "recovery_codes_left": 0}


def test_without_it_an_operator_is_not_locked_out_of_their_account(client, operator):
    token = _password(client)["access_token"]

    assert client.post("/auth/refresh", headers=_auth(token)).status_code == 200
    body = {"current_password": PASSWORD, "new_password": "another-good-password"}
    changed = client.post("/auth/password", json=body, headers=_auth(token))
    assert changed.status_code == 200
    assert _start(client, changed.json()["access_token"]).status_code == 200


def test_setting_up_shows_a_picture_and_opens_the_console(client, operator, protected):
    assert _console(client, protected["access_token"]) == 200
    assert protected["must_set_up_two_step"] is False
    assert len(set(protected["recovery_codes"])) == 10
    state = client.get("/auth/two-step", headers=_auth(protected["access_token"])).json()
    assert state == {"on": True, "recovery_codes_left": 10}


def test_the_picture_holds_the_address_for_the_app(client, operator):
    started = _start(client, _password(client)["access_token"]).json()

    assert started["picture"].startswith("data:image/svg+xml")
    assert started["address"].startswith("otpauth://totp/Ceylon%20Bellezza:team%40example.com?")
    assert f"secret={started['key']}" in started["address"]


def test_setup_needs_a_right_code(client, operator):
    token = _password(client)["access_token"]
    started = _start(client, token).json()
    body = {"setup_token": started["setup_token"], "code": two_step.code_at(started["key"], NOW + 50)}

    assert client.post("/auth/two-step/confirm", json=body, headers=_auth(token)).status_code == 422
    assert _console(client, token) == 428


def test_setup_of_someone_else_cannot_be_confirmed(client, operator, db_session):
    other = PlatformAdmin(email="other@example.com", password_hash="x")
    db_session.add(other)
    db_session.commit()
    started = _start(client, session_token(other)).json()
    body = {"setup_token": started["setup_token"], "code": two_step.code_at(started["key"], NOW)}

    response = client.post("/auth/two-step/confirm", json=body, headers=_auth(_password(client)["access_token"]))

    assert response.status_code == 422


def test_a_temporary_password_is_replaced_first(client, operator, db_session):
    operator.must_change_password = True
    db_session.commit()

    assert _start(client, _password(client)["access_token"]).status_code == 428


def test_password_alone_opens_nothing(client, protected):
    login = _password(client)

    assert login["access_token"] is None
    for path in ("/admin/leads", "/auth/two-step"):
        assert client.get(path, headers=_auth(login["code_token"])).status_code == 401
    assert client.post("/auth/refresh", headers=_auth(login["code_token"])).status_code == 401


def test_password_and_code_sign_in(client, protected, clock):
    right = two_step.code_at(protected["key"], clock["now"])

    signed_in = _code(client, f"{right[:3]} {right[3:]}")  # as the apps show it

    assert signed_in.status_code == 200
    assert _console(client, signed_in.json()["access_token"]) == 200


def test_older_sessions_end_when_it_is_turned_on(client, protected):
    assert _console(client, protected["before"]) == 401
    assert client.post("/auth/refresh", headers=_auth(protected["before"])).status_code == 401


@pytest.mark.parametrize("away, status", [(-2, 401), (-1, 200), (1, 200), (2, 401)])
def test_only_the_codes_next_to_now_work(client, protected, clock, away, status):
    assert _code(client, two_step.code_at(protected["key"], clock["now"] + away)).status_code == status


def test_a_code_works_once(client, protected, clock):
    code = two_step.code_at(protected["key"], clock["now"])

    assert _code(client, code).status_code == 200
    assert _code(client, code).status_code == 401
    assert _code(client, two_step.code_at(protected["key"], clock["now"] - 1)).status_code == 401  # nor an earlier one
    assert _code(client, two_step.code_at(protected["key"], clock["now"] + 1)).status_code == 200


@pytest.mark.parametrize("code", ["", "000000", "²²²²²²", "abcdef", "AAAA-AAAA-AAAA-AAAA"])
def test_wrong_codes_are_refused(client, protected, code):
    assert _code(client, code).status_code == 401


def test_a_recovery_code_works_once_and_is_logged(client, protected, db_session):
    first = protected["recovery_codes"][0]

    signed_in = _code(client, first.lower())

    assert signed_in.status_code == 200
    assert _code(client, first).status_code == 401
    state = client.get("/auth/two-step", headers=_auth(signed_in.json()["access_token"])).json()
    assert state["recovery_codes_left"] == 9
    assert db_session.query(AuditEntry).filter_by(action="account.recovery_code_used").count() == 1


def test_attempts_are_limited_for_the_account(client, protected, clock):
    waiting = _password(client)["code_token"]

    assert [_code(client, "000000", waiting).status_code for _ in range(11)] == [401] * 10 + [429]
    assert _code(client, two_step.code_at(protected["key"], clock["now"]), waiting).status_code == 429


def _wait_for_the_short_limit(db_session):
    """As if 15 minutes had passed: every shorter count is over."""
    soon = datetime.now(timezone.utc) + timedelta(hours=1)
    db_session.query(RateLimit).filter(RateLimit.expires_at < soon).delete()
    db_session.commit()


def test_guessing_slowly_is_limited_for_the_day_until_the_password_changes(client, protected, clock, db_session):
    statuses = []
    for _ in range(4):
        waiting = _password(client)["code_token"]
        statuses += [_code(client, "000000", waiting).status_code for _ in range(10)]
        _wait_for_the_short_limit(db_session)
    assert statuses == [401] * 30 + [429] * 10

    db_session.query(PlatformAdmin).one().set_password(PASSWORD)  # whoever was guessing no longer gets this far
    db_session.commit()
    assert _code(client, two_step.code_at(protected["key"], clock["now"])).status_code == 200


@pytest.mark.parametrize("kind", ["app", "recovery"])
def test_the_same_code_twice_at_once_works_once(client, protected, clock, own_sessions, kind):
    code = two_step.code_at(protected["key"], clock["now"]) if kind == "app" else protected["recovery_codes"][0]
    waiting = _password(client)["code_token"]

    with ThreadPoolExecutor(4) as pool:
        statuses = list(pool.map(lambda _: _code(client, code, waiting).status_code, range(4)))

    assert sorted(statuses) == [200, 401, 401, 401]


def test_the_second_step_ends_with_a_new_password(client, protected, clock, db_session):
    waiting = _password(client)["code_token"]
    db_session.query(PlatformAdmin).one().set_password("another-good-password")
    db_session.commit()

    assert _code(client, two_step.code_at(protected["key"], clock["now"]), waiting).status_code == 401


def test_other_tokens_are_not_a_first_step(client, protected, clock):
    code = two_step.code_at(protected["key"], clock["now"])

    assert _code(client, code, protected["access_token"]).status_code == 401
    assert _code(client, code, "nonsense").status_code == 401


def test_it_cannot_be_set_up_twice(client, protected):
    assert _start(client, protected["access_token"]).status_code == 409


def test_turning_off_needs_password_and_code(client, protected, clock, db_session):
    def turn_off(password, code):
        body = {"password": password, "code": code}
        return client.post("/auth/two-step/off", json=body, headers=_auth(protected["access_token"]))

    right = two_step.code_at(protected["key"], clock["now"])
    assert turn_off("wrong", right).status_code == 422
    assert turn_off(PASSWORD, "000000").status_code == 422
    done = turn_off(PASSWORD, right)

    assert done.status_code == 200
    assert done.json()["must_set_up_two_step"] is True
    assert _console(client, protected["access_token"]) == 401
    assert _console(client, done.json()["access_token"]) == 428
    actions = [entry.action for entry in db_session.query(AuditEntry).order_by(AuditEntry.id)]
    assert actions == ["account.two_step_on", "account.two_step_off"]


def test_nothing_secret_is_stored_or_logged(client, protected, db_session):
    stored = str(db_session.execute(text("SELECT * FROM platform_admins")).all())
    logged = str([entry.changes for entry in db_session.query(AuditEntry)])

    for secret in (protected["key"], *protected["recovery_codes"], protected["recovery_codes"][0].replace("-", "")):
        assert secret not in stored + logged


NEW_SECRET = "another-secret-key-for-the-tests-only"


def test_a_changed_server_secret_is_said_plainly_and_recovery_codes_still_work(client, protected, clock, monkeypatch):
    monkeypatch.setattr("app.config.settings.jwt_secret_key", NEW_SECRET)

    refused = _code(client, two_step.code_at(protected["key"], clock["now"]))

    assert refused.status_code == 401
    assert "recovery code" in refused.json()["detail"]
    assert _code(client, protected["recovery_codes"][0]).status_code == 200


def test_keys_move_to_a_new_server_secret_when_the_old_one_is_given(client, protected, clock, monkeypatch):
    monkeypatch.setattr("app.config.settings.two_step_previous_secret", settings.jwt_secret_key)
    monkeypatch.setattr("app.config.settings.jwt_secret_key", NEW_SECRET)
    assert _code(client, two_step.code_at(protected["key"], clock["now"])).status_code == 200

    monkeypatch.setattr("app.config.settings.two_step_previous_secret", "")  # removed once everyone has signed in

    assert _code(client, two_step.code_at(protected["key"], clock["now"] + 1)).status_code == 200


def test_salon_staff_are_not_asked(client, db_session):
    salon = Salon(slug="s", name="S", category="unisex", address="A", city="C")
    db_session.add(salon)
    db_session.commit()
    db_session.add(SalonAdmin(salon_id=salon.id, email=EMAIL, password_hash=hash_password(PASSWORD)))
    db_session.commit()

    login = client.post("/auth/salon-admin/login", json={"email": EMAIL, "password": PASSWORD}).json()

    assert client.get("/dashboard/services", headers=_auth(login["access_token"])).status_code == 200
    assert client.get("/auth/two-step", headers=_auth(login["access_token"])).status_code == 401


def test_the_reset_command_lets_a_locked_out_operator_start_again(client, protected, db_session, monkeypatch, capsys):
    monkeypatch.setattr(reset_two_step, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr("builtins.input", lambda prompt: EMAIL)

    reset_two_step.main([EMAIL, "--reason", "Lost phone, checked by video call"])

    db_session.expire_all()
    assert _console(client, protected["access_token"]) == 401
    assert _password(client)["must_set_up_two_step"] is True
    entry = db_session.query(AuditEntry).filter_by(action="account.two_step_reset").one()
    assert (entry.actor_role, entry.actor_email) == ("command", getpass.getuser())  # not as if the operator did it
    assert entry.target == f"{EMAIL}: Lost phone, checked by video call"


def test_the_reset_command_needs_a_reason(monkeypatch):
    with pytest.raises(SystemExit):
        reset_two_step.main([EMAIL])


@pytest.mark.parametrize("email, typed", [(EMAIL, "no"), ("missing@example.com", "missing@example.com")])
def test_the_reset_command_changes_nothing_by_mistake(client, protected, db_session, monkeypatch, email, typed):
    monkeypatch.setattr(reset_two_step, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr("builtins.input", lambda prompt: typed)

    with pytest.raises(SystemExit, match="Nothing was changed"):
        reset_two_step.main([email, "--reason", "Lost phone"])

    assert _console(client, protected["access_token"]) == 200
