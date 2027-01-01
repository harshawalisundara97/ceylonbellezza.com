import ast
from pathlib import Path

import pytest
from sqlalchemy import text

from app import two_step
from app.auth.security import hash_password, verify_password
from app.models import PlatformAdmin, Salon, SalonAdmin
from scripts import rotate_admin_password, seed_demo_activity, seed_demo_data
from scripts.demo_guard import demo_key, demo_password, is_local_database, require_demo_database
from tests.conftest import TestSessionLocal

LOCAL_URL = "postgresql://user:pw@localhost:5432/dev"
REMOTE_URL = "postgresql://user:pw@db.example.com/app"
GOOD_PASSWORD = "a-long-test-password"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in (
        "ALLOW_DEMO_SEED",
        "DEMO_PLATFORM_ADMIN_PASSWORD",
        "DEMO_PLATFORM_ADMIN_TWO_STEP_KEY",
        "DEMO_OWNER_PASSWORD",
        "PGHOST",
        "PGHOSTADDR",
        "PGSERVICE",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    "url",
    [
        LOCAL_URL,
        "postgresql://user:pw@127.0.0.1/dev",
        "postgresql://user:pw@[::1]:5432/dev",
        "postgresql:///dev",
        "postgresql:///dev?host=/var/run/postgresql",
    ],
)
def test_local_databases_are_recognised(url):
    assert is_local_database(url) is True


@pytest.mark.parametrize(
    "url",
    [
        REMOTE_URL,
        "postgresql://user:pw@localhost.example.com/app",
        "postgresql:///app?host=db.example.com",
        "postgresql://user:pw@localhost/app?host=db.example.com",
        "postgresql://user:pw@localhost/app?hostaddr=203.0.113.5",
        "postgresql:///app?host=localhost,db.example.com",
        "postgresql:///app?service=production",
    ],
)
def test_remote_databases_are_recognised(url):
    assert is_local_database(url) is False


@pytest.mark.parametrize("variable", ["PGHOST", "PGHOSTADDR", "PGSERVICE"])
def test_remote_host_from_environment_is_recognised(monkeypatch, variable):
    monkeypatch.setenv(variable, "db.example.com")
    assert is_local_database("postgresql:///app") is False


def test_guard_needs_the_flag(monkeypatch):
    with pytest.raises(SystemExit, match="ALLOW_DEMO_SEED"):
        require_demo_database(LOCAL_URL)
    monkeypatch.setenv("ALLOW_DEMO_SEED", "false")
    with pytest.raises(SystemExit, match="ALLOW_DEMO_SEED"):
        require_demo_database(LOCAL_URL)
    monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
    require_demo_database(LOCAL_URL)


def test_flag_does_not_allow_a_remote_database(monkeypatch):
    monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
    with pytest.raises(SystemExit) as refused:
        require_demo_database(REMOTE_URL)
    assert "on this computer" in str(refused.value)
    assert "pw" not in str(refused.value)


@pytest.mark.parametrize("script", [seed_demo_data, seed_demo_activity])
@pytest.mark.parametrize("arguments", [[], ["--remove"]])
def test_scripts_stop_before_touching_the_database(monkeypatch, script, arguments):
    def fail():
        raise AssertionError("the database was opened")

    monkeypatch.setattr(script, "SessionLocal", fail)
    monkeypatch.setattr("sys.argv", ["script", *arguments])
    with pytest.raises(SystemExit, match="Nothing was changed"):
        script.main()


def test_demo_password_is_random_when_not_set():
    first, first_generated = demo_password("DEMO_OWNER_PASSWORD")
    second, _ = demo_password("DEMO_OWNER_PASSWORD")
    assert first_generated is True
    assert first != second
    assert len(first) >= 20


def test_demo_password_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("DEMO_OWNER_PASSWORD", GOOD_PASSWORD)
    assert demo_password("DEMO_OWNER_PASSWORD") == (GOOD_PASSWORD, False)


def test_short_demo_password_is_refused_without_showing_it(monkeypatch):
    monkeypatch.setenv("DEMO_OWNER_PASSWORD", "short-one")
    with pytest.raises(SystemExit) as refused:
        demo_password("DEMO_OWNER_PASSWORD")
    assert "short-one" not in str(refused.value)


def test_demo_key_is_random_or_from_the_environment(monkeypatch):
    first, generated = demo_key("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY")
    assert generated is True
    assert first != demo_key("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY")[0]
    monkeypatch.setenv("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY", first)
    assert demo_key("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY") == (first, False)


@pytest.mark.parametrize("key", ["not base32!", "GEZDGNBV"])
def test_bad_demo_key_is_refused_without_showing_it(monkeypatch, key):
    monkeypatch.setenv("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY", key)
    with pytest.raises(SystemExit, match="Nothing was changed") as refused:
        demo_key("DEMO_PLATFORM_ADMIN_TWO_STEP_KEY")
    assert key not in str(refused.value)


def test_no_password_is_written_in_the_scripts():
    for path in Path(seed_demo_data.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            pairs = []
            if isinstance(node, ast.Dict):
                pairs = [(getattr(key, "value", None), value) for key, value in zip(node.keys, node.values)]
            elif isinstance(node, ast.Assign):
                pairs = [(getattr(target, "id", None), node.value) for target in node.targets]
            for name, value in pairs:
                if isinstance(name, str) and name.lower().endswith("password"):
                    assert not isinstance(value, ast.Constant), f"{path.name}:{node.lineno}"


def test_seeding_creates_working_sign_ins_and_can_run_twice(client, db_session, monkeypatch, capsys):
    monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
    monkeypatch.setenv("DEMO_PLATFORM_ADMIN_PASSWORD", GOOD_PASSWORD)
    monkeypatch.setattr(seed_demo_data.settings, "database_url", LOCAL_URL)
    monkeypatch.setattr(seed_demo_data, "SessionLocal", TestSessionLocal)

    seed_demo_data.main()
    output = capsys.readouterr().out
    assert GOOD_PASSWORD not in output
    owner_password = output.split("demo owners, shown once: ")[1].splitlines()[0]
    assert db_session.query(Salon).count() == len(seed_demo_data.SALONS)

    platform_login = client.post(
        "/auth/platform-admin/login",
        json={"email": seed_demo_data.PLATFORM_ADMIN_EMAIL, "password": GOOD_PASSWORD},
    )
    owner_login = client.post(
        "/auth/salon-admin/login",
        json={"email": seed_demo_data.SALONS[-1]["admin_email"], "password": owner_password},
    )
    key = output.split("authenticator app, shown once: ")[1].splitlines()[0]
    second_step = client.post(
        "/auth/platform-admin/code",
        json={"code_token": platform_login.json()["code_token"], "code": two_step.code_at(key, two_step.current_step())},
    )
    assert second_step.status_code == 200
    assert owner_login.status_code == 200

    monkeypatch.delenv("DEMO_PLATFORM_ADMIN_PASSWORD")
    seed_demo_data.main()
    second_output = capsys.readouterr().out
    assert "shown once" not in second_output
    assert db_session.query(Salon).count() == len(seed_demo_data.SALONS)


def _add_admins(db_session):
    salon = Salon(slug="s", name="S", category="unisex", address="1 Road", city="Kandy")
    db_session.add(salon)
    db_session.flush()
    db_session.add_all(
        [
            PlatformAdmin(email="same@example.com", password_hash=hash_password("old-password")),
            SalonAdmin(salon_id=salon.id, email="same@example.com", password_hash=hash_password("old-password")),
        ]
    )
    db_session.commit()


def _type_passwords(monkeypatch, *answers):
    replies = iter(answers)
    monkeypatch.setattr(rotate_admin_password.getpass, "getpass", lambda prompt: next(replies))
    monkeypatch.setattr(rotate_admin_password, "SessionLocal", TestSessionLocal)


@pytest.mark.parametrize("account_type, changed, unchanged", [
    ("platform", PlatformAdmin, SalonAdmin),
    ("salon", SalonAdmin, PlatformAdmin),
])
def test_rotation_changes_only_the_chosen_account(db_session, monkeypatch, capsys, account_type, changed, unchanged):
    _add_admins(db_session)
    _type_passwords(monkeypatch, GOOD_PASSWORD, GOOD_PASSWORD)

    rotate_admin_password.main([account_type, "same@example.com"])

    db_session.expire_all()
    assert verify_password(GOOD_PASSWORD, db_session.query(changed).one().password_hash)
    assert not verify_password("old-password", db_session.query(changed).one().password_hash)
    assert verify_password("old-password", db_session.query(unchanged).one().password_hash)
    assert GOOD_PASSWORD not in capsys.readouterr().out


@pytest.mark.parametrize("email, answers", [
    ("same@example.com", ["too-short"]),
    ("same@example.com", ["x" * 73]),
    ("same@example.com", [GOOD_PASSWORD, "something-different"]),
    ("missing@example.com", []),
])
def test_rotation_refuses_bad_input(db_session, monkeypatch, email, answers):
    _add_admins(db_session)
    _type_passwords(monkeypatch, *answers)

    with pytest.raises(SystemExit, match="Nothing was changed"):
        rotate_admin_password.main(["platform", email])

    db_session.expire_all()
    assert verify_password("old-password", db_session.query(PlatformAdmin).one().password_hash)


def test_password_set_with_the_readme_sql_works(client, db_session):
    _add_admins(db_session)
    db_session.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
    db_session.execute(
        text("UPDATE platform_admins SET password_hash = crypt(:new, gen_salt('bf', 12)) WHERE email = :email"),
        {"new": GOOD_PASSWORD, "email": "same@example.com"},
    )
    db_session.commit()
    credentials = {"email": "same@example.com", "password": GOOD_PASSWORD}
    assert client.post("/auth/platform-admin/login", json=credentials).status_code == 200
    credentials["password"] = "old-password"
    assert client.post("/auth/platform-admin/login", json=credentials).status_code == 401
