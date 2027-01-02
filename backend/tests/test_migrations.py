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


def test_commission_already_taken_back_stays_with_its_stylist(alembic_config, old_data):
    command.upgrade(alembic_config, "a1c4e7b20025")
    salon, sale, payment, stylist = (f"00000000-0000-0000-0000-00000000000{n}" for n in (1, 6, 7, 3))
    _run(
        "INSERT INTO sales (id, salon_id, number, customer_name, subtotal, discount, discount_reason, total, created_at) "
        "VALUES (CAST(:sale AS uuid), CAST(:salon AS uuid), 1, 'A', 1500, 0, '', 1500, now())", sale=sale, salon=salon,
    )
    for position, line, kind in ((0, "a", "service"), (1, "b", "extra")):
        _run(
            "INSERT INTO sale_lines (id, sale_id, position, kind, name, quantity, unit_price, amount, staff_id, commission) VALUES "
            "(CAST(:id AS uuid), CAST(:sale AS uuid), :position, :kind, 'x', 1, 750, 750, CAST(:stylist AS uuid), 75)",
            id=f"00000000-0000-0000-0000-00000000000{line}", sale=sale, position=position, kind=kind, stylist=stylist,
        )
    _run(
        "INSERT INTO payments (id, salon_id, sale_id, kind, method, amount, reason, commission, created_at) VALUES "
        "(CAST(:id AS uuid), CAST(:salon AS uuid), CAST(:sale AS uuid), 'refund', 'cash', 500, 'x', 50, now())",
        id=payment, salon=salon, sale=sale,
    )

    command.upgrade(alembic_config, "head")

    assert [(str(r["payment_id"]), str(r["staff_id"]), r["amount"]) for r in _run("SELECT * FROM refund_commissions")] == [(payment, stylist, 50)]
    command.downgrade(alembic_config, "a1c4e7b20025")
    assert _run("SELECT commission FROM payments")[0]["commission"] == 50


def test_receipts_from_before_tax_stay_without_it(alembic_config, old_data):
    command.upgrade(alembic_config, "a1c4e7b20028")
    _run(
        "INSERT INTO sales (id, salon_id, number, customer_name, subtotal, discount, discount_reason, total, created_at) VALUES "
        "('00000000-0000-0000-0000-000000000006', '00000000-0000-0000-0000-000000000001', 1, 'A', 1500, 0, '', 1500, now())"
    )
    command.upgrade(alembic_config, "head")
    assert [tuple(row.values()) for row in _run("SELECT tax_rate, tax_number, tax, undone_at FROM sales")] == [(0, "", 0, None)]

    command.downgrade(alembic_config, "a1c4e7b20028")
    assert _run("SELECT total FROM sales")[0]["total"] == 1500


def test_bookings_and_receipts_from_before_options_stay_as_they_were(alembic_config, old_data):
    command.upgrade(alembic_config, "a1c4e7b20030")
    agreed = "SELECT id, service_id, staff_id, starts_at, ends_at, price FROM booking_services ORDER BY id"
    before = [tuple(row.values()) for row in _run(agreed)]
    assert len(before) == 2
    menu = "SELECT name, price, duration_minutes FROM services"

    command.upgrade(alembic_config, "head")
    assert [tuple(row.values()) for row in _run(agreed)] == before
    assert {row["option_name"] for row in _run("SELECT option_name FROM booking_services")} == {None}
    assert [tuple(row.values()) for row in _run(menu)] == [("Cut", 1500, 45)]

    _run(
        "INSERT INTO service_options (id, salon_id, service_id, position, name, price, duration_minutes) "
        "SELECT gen_random_uuid(), salon_id, id, 0, 'Long', 2500, 60 FROM services"
    )
    _run("UPDATE booking_services SET option_name = 'Long'")
    _run(
        "INSERT INTO sales (id, salon_id, number, customer_name, subtotal, discount, discount_reason, total, created_at) VALUES "
        "('00000000-0000-0000-0000-000000000006', '00000000-0000-0000-0000-000000000001', 1, 'A', 1500, 0, '', 1500, now())"
    )
    _run(
        "INSERT INTO sale_lines (id, sale_id, position, kind, name, quantity, unit_price, amount) VALUES "
        "(gen_random_uuid(), '00000000-0000-0000-0000-000000000006', 0, 'service', repeat('x', 213), 1, 1500, 1500)"
    )
    command.downgrade(alembic_config, "a1c4e7b20030")
    assert [tuple(row.values()) for row in _run(agreed)] == before
    assert [tuple(row.values()) for row in _run(menu)] == [("Cut", 1500, 45)]
    assert _run("SELECT length(name) AS n FROM sale_lines")[0]["n"] == 150


def test_every_booking_becomes_a_visit_with_one_service(alembic_config, old_data):
    command.upgrade(alembic_config, "a1c4e7b20029")
    agreed = "SELECT id, salon_id, service_id, staff_id, scheduled_at, ends_at, price FROM bookings ORDER BY id"
    _run("UPDATE bookings SET price = 999.5, staff_id = NULL WHERE id = '00000000-0000-0000-0000-000000000005'")
    before = [tuple(row.values()) for row in _run(agreed)]

    command.upgrade(alembic_config, "head")

    lines = "SELECT booking_id, salon_id, service_id, staff_id, starts_at, ends_at, price FROM booking_services WHERE position = 0 ORDER BY booking_id"
    assert [tuple(row.values()) for row in _run(lines)] == before == [tuple(row.values()) for row in _run(agreed)]
    assert _run("SELECT count(*) AS n FROM booking_services")[0]["n"] == 2

    _run(
        "INSERT INTO booking_services (id, salon_id, booking_id, position, service_id, staff_id, starts_at, ends_at, price) "
        "SELECT gen_random_uuid(), salon_id, booking_id, 1, service_id, staff_id, ends_at, ends_at, 0 FROM booking_services"
    )
    command.downgrade(alembic_config, "a1c4e7b20029")
    assert [tuple(row.values()) for row in _run(agreed)] == before
