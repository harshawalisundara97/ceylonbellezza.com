"""Runs the real migrations: from the release before this file, with data, to the newest and back."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.config import settings
from tests.conftest import test_engine

BACKEND = Path(__file__).resolve().parent.parent
BEFORE = "7e0680c5dc8b"


@pytest.fixture()
def alembic_config(monkeypatch):
    # alembic/env.py reads the address from settings; point it at the test database.
    monkeypatch.setattr(settings, "database_url", settings.test_database_url)
    config = Config()  # no ini file, so logging is left alone
    config.set_main_option("script_location", str(BACKEND / "alembic"))

    def reset():
        with test_engine.begin() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))

    reset()
    yield config
    reset()


def _run(sql, **values):
    with test_engine.begin() as connection:
        result = connection.execute(text(sql), values)
        return result.mappings().all() if result.returns_rows else None


@pytest.fixture()
def old_data(alembic_config):
    command.upgrade(alembic_config, BEFORE)
    start = datetime(2026, 8, 1, 4, 30, tzinfo=timezone.utc)
    _run(
        "INSERT INTO salons (id, slug, name, category, address, city, status, enabled_modules, template_settings, created_at) "
        "VALUES ('00000000-0000-0000-0000-000000000001', 's', 'S', 'unisex', 'A', 'C', 'active', '{}', '{}', now())"
    )
    _run(
        "INSERT INTO services (id, salon_id, name, description, category, price, duration_minutes) VALUES "
        "('00000000-0000-0000-0000-000000000002', '00000000-0000-0000-0000-000000000001', 'Cut', '', 'hair', 1500, 45)"
    )
    _run(
        "INSERT INTO staff (id, salon_id, name, bio) VALUES "
        "('00000000-0000-0000-0000-000000000003', '00000000-0000-0000-0000-000000000001', 'N', '')"
    )
    _run("INSERT INTO platform_admins (id, email, password_hash) VALUES ('00000000-0000-0000-0000-000000000009', 'o@example.com', 'x')")
    # Two overlapping bookings: the old rules allowed them, so the migration has to cope.
    for number, minutes in (("4", 0), ("5", 15)):
        _run(
            "INSERT INTO bookings (id, salon_id, service_id, staff_id, customer_name, customer_phone, customer_email, "
            "gender, scheduled_at, status) VALUES (CAST(:id AS uuid), '00000000-0000-0000-0000-000000000001', "
            "'00000000-0000-0000-0000-000000000002', '00000000-0000-0000-0000-000000000003', 'A', '1', 'a@example.com', "
            "'female', :at, 'pending')",
            id=f"00000000-0000-0000-0000-00000000000{number}",
            at=start + timedelta(minutes=minutes),
        )
    return start


def test_upgrade_keeps_and_completes_existing_bookings(alembic_config, old_data):
    command.upgrade(alembic_config, "head")

    rows = _run("SELECT * FROM bookings ORDER BY scheduled_at")
    assert len(rows) == 2
    assert rows[0]["ends_at"] == old_data + timedelta(minutes=45)
    assert rows[0]["price"] == 1500
    assert len({row["reference"] for row in rows}) == 2
    assert len(_run("SELECT * FROM staff_services")) == 1
    (operator,) = _run("SELECT * FROM platform_admins")
    assert (operator["email"], operator["two_step_secret"], operator["recovery_codes"]) == ("o@example.com", None, [])


def test_migrations_match_the_models(alembic_config):
    command.upgrade(alembic_config, "head")

    command.check(alembic_config)  # raises if a model change has no migration


def test_downgrade_keeps_bookings(alembic_config, old_data):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, BEFORE)

    assert len(_run("SELECT id FROM bookings")) == 2


def test_downgrade_when_a_cancelled_time_was_booked_again(alembic_config, old_data):
    """The old rule counted cancelled bookings too, so only the active one keeps the stylist."""
    command.upgrade(alembic_config, "head")
    copy = (
        "INSERT INTO bookings (id, salon_id, service_id, staff_id, customer_name, customer_phone, customer_email, gender, "
        "scheduled_at, ends_at, status, price, reference) SELECT gen_random_uuid(), salon_id, service_id, staff_id, :name, '1', '', gender, "
        "scheduled_at, ends_at, 'cancelled', price, :name FROM bookings WHERE scheduled_at = :at AND status = 'pending'"
    )
    _run(copy, name="first", at=old_data)
    _run(copy, name="second", at=old_data)
    _run(copy, name="alone", at=old_data + timedelta(minutes=15))
    _run("DELETE FROM bookings WHERE scheduled_at = :at AND status = 'pending'", at=old_data + timedelta(minutes=15))

    command.downgrade(alembic_config, BEFORE)

    rows = {row["customer_name"]: row["staff_id"] is not None for row in _run("SELECT customer_name, staff_id FROM bookings")}
    assert rows == {"A": True, "first": False, "second": False, "alone": True}
