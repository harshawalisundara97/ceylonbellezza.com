"""CBZ-060 and CBZ-062: totals come from the API, and stay quick."""

import csv
import io
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app import localtime
from app.models import Booking, Salon, Service, Staff
from tests.conftest import owner_token

MONTH = "?from_date=2026-06-01&to_date=2026-06-30"


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add_all(Service(salon_id=salon.id, name=n, category="hair", price=1000, duration_minutes=30) for n in ("Cut", "=Colour"))
    db_session.add_all(Staff(salon_id=salon.id, name=n, bio="") for n in ("Amal", "Nadeesha"))
    db_session.commit()
    return salon


@pytest.fixture()
def call(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda path, method="GET", body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def add(db_session, salon):
    names = {row.name: row.id for model in (Service, Staff) for row in db_session.query(model)}

    def _add(when, status="completed", service="Cut", staff="Amal", price="1000", who="jane"):
        booking = Booking(
            salon_id=salon.id, service_id=names[service], staff_id=names[staff] if staff else None, customer_name=who,
            customer_phone="0771234567", customer_email=f"{who}@x.lk", gender="female", scheduled_at=when,
            ends_at=when + timedelta(minutes=30), price=price, status=status,
        )
        db_session.add(booking)
        db_session.commit()
        return booking

    return _add


def _utc(*parts):
    return datetime(*parts, tzinfo=timezone.utc)


@pytest.fixture()
def known(add, call):
    """The known set: worked out by hand below."""
    add(_utc(2026, 5, 20, 5), who="old")
    add(_utc(2026, 5, 31, 19), who="old", price="1500")  # 00:30 on 1 June in Sri Lanka
    paid = add(_utc(2026, 6, 10, 5), who="new", service="=Colour", staff="Nadeesha", price="2500.50")
    add(_utc(2026, 6, 10, 6), "no_show", staff="Nadeesha", who="late")
    add(_utc(2026, 6, 11, 6), "cancelled", who="late")
    add(_utc(2026, 6, 12, 6), "confirmed", staff=None, who="late")
    add(_utc(2026, 6, 30, 18, 45), who="july")  # 1 July in Sri Lanka
    return paid


def test_report_of_a_known_month(call, known):
    report = call(f"/reports{MONTH}").json()
    assert report["statuses"] == {"pending": 0, "confirmed": 1, "completed": 2, "no_show": 1, "cancelled": 1}
    assert (report["value"], report["clients"], report["new_clients"]) == (4000.5, 2, 1)
    row = lambda r: (r["name"], r["booked"], r["completed"], r["no_shows"], r["value"])
    assert [row(r) for r in report["services"]] == [("Cut", 3, 1, 1, 1500), ("=Colour", 1, 1, 0, 2500.5)]
    assert [row(r) for r in report["staff"]] == [("Nadeesha", 2, 1, 1, 2500.5), ("Amal", 1, 1, 0, 1500), ("Any stylist", 1, 0, 0, 0)]
    days = {d["day"]: (d["booked"], d["value"]) for d in report["days"]}
    assert len(days) == 30 and days["2026-06-01"] == (1, 1500) and days["2026-06-10"] == (2, 2500.5) and days["2026-06-30"] == (0, 0)


def test_money_in_the_report_is_what_was_recorded(call, add):
    body = {"booking_id": str(add(_utc(2026, 6, 10, 5)).id), "payments": [{"method": "cash", "amount": "1000"}]}
    sale = call("/sales", "POST", body).json()
    call(f"/sales/{sale['id']}/refunds", "POST", {"method": "cash", "amount": "250", "reason": "x"})
    today = call("/reports").json()
    assert (today["taken"], today["refunded"], today["value"]) == (1000, 250, 0)


def test_export(call, known):
    call("/sales", "POST", {"booking_id": str(known.id), "payments": [{"method": "cash", "amount": "2500.50"}]})
    answer = call(f"/reports/bookings.csv{MONTH}")
    assert answer.headers["content-disposition"] == 'attachment; filename="bookings-2026-06-01-to-2026-06-30.csv"'
    rows = list(csv.DictReader(io.StringIO(answer.text.lstrip("\ufeff"))))
    assert len(rows) == 5 and (rows[0]["Day"], rows[0]["Time"]) == ("2026-06-01", "00:30")
    # A name that looks like a formula stays text.
    assert (rows[1]["Service"], rows[1]["Price"], rows[1]["Paid"]) == ("'=Colour", "2500.50", "2500.50")
    assert "@x.lk" not in answer.text and "077" not in answer.text


def test_overview(call, add):
    noon = localtime.day_start(localtime.today()) + timedelta(hours=12)
    add(noon, "pending", who="a")
    add(noon + timedelta(hours=1), "cancelled", who="b")
    add(noon + timedelta(days=7), "pending", who="c")
    add(noon + timedelta(days=8), "confirmed", who="d")
    add(noon - timedelta(days=29), price="700", who="a")
    add(noon - timedelta(days=30), price="99", who="e")
    seen = call("/overview").json()
    assert [b["customer_name"] for b in seen["today"]] == ["a"]
    assert (seen["coming"], seen["coming_pending"], seen["pending_count"], len(seen["pending"])) == (1, 1, 2, 2)
    assert (seen["value_30"], seen["clients_30"], seen["statuses_30"]["completed"], seen["has_bookings"]) == (700, 2, 1, True)
    assert (len(seen["days"]), seen["days"][14]["booked"], seen["days"][-1]["booked"]) == (22, 1, 1)
    assert [(m["week"], m["completed_30"]) for m in seen["team"]] == [(1, 1)]
    assert [(s["name"], s["booked"]) for s in seen["services_90"]] == [("Cut", 3)]


def test_history_of_one_stylist(call, add, db_session):
    for day in (1, 2, 3):
        add(_utc(2026, 6, day, 5), who=f"c{day}")
    add(_utc(2026, 6, 4, 5), staff="Nadeesha")
    amal = db_session.query(Staff).filter_by(name="Amal").one().id
    rows = call(f"/bookings{MONTH}&staff_id={amal}&newest_first=true&limit=2").json()
    assert [b["customer_name"] for b in rows] == ["c3", "c2"]


def test_a_new_salon_has_an_empty_report(call):
    assert call("/overview").json()["has_bookings"] is False
    report = call("/reports").json()
    assert (report["value"], report["clients"], report["services"], len(report["days"])) == (0, 0, [], 1)


def test_quick_with_ten_thousand_bookings(call, salon, db_session):
    service, (one, two) = db_session.query(Service).first().id, [s.id for s in db_session.query(Staff)]
    now = localtime.day_start(date.today())
    db_session.bulk_insert_mappings(Booking, [
        {
            "id": uuid.uuid4(), "salon_id": salon.id, "service_id": service, "staff_id": (one, two)[n % 2], "customer_name": f"Client {n % 2000}",
            "customer_phone": f"07{n % 2000:08d}", "customer_email": f"c{n % 2000}@x.lk", "gender": "female",
            "scheduled_at": now - timedelta(hours=n - 200), "ends_at": now - timedelta(hours=n - 200, minutes=-30),
            "price": 1000, "status": "completed" if n > 200 else "confirmed", "reference": f"CB-{n:08d}",
        }
        for n in range(10_000)
    ])
    db_session.execute(text(
        "INSERT INTO booking_services (id, salon_id, booking_id, position, service_id, staff_id, starts_at, ends_at, price) "
        "SELECT gen_random_uuid(), salon_id, id, 0, service_id, staff_id, scheduled_at, ends_at, price FROM bookings b "
        "WHERE NOT EXISTS (SELECT 1 FROM booking_services WHERE booking_id = b.id)"
    ))
    db_session.commit()
    call("/clients")  # gives the bookings their clients, once
    year = f"?from_date={date.today() - timedelta(days=364)}&to_date={date.today()}"
    for path in ("/overview", f"/reports{year}", "/clients", "/clients?q=client%2019&sort=visits", "/clients?skip=1950"):
        started = time.perf_counter()
        assert call(path).status_code == 200
        assert time.perf_counter() - started < 1, path
