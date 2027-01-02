"""CBZ-129: tax on receipts for registered salons. Prices include it, and receipts already given never change."""

import csv
import io
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest

from app import localtime, messages, tax
from app.models import AuditEntry, Booking, ClientRecord, Package, Product, Sale, Salon, Service, TaxSetting
from tests.conftest import member_token, owner_token

NUMBER = "123456789-7000"


def make_salon(db, slug="one"):
    salon = Salon(slug=slug, name=slug.title(), category="unisex", address="1 Main St", city="Colombo")
    db.add(salon)
    db.flush()
    db.add_all([
        Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30),
        Product(salon_id=salon.id, name="Shampoo", price=Decimal("99.99"), stock=50),
        ClientRecord(salon_id=salon.id, name="Jane", phone="0771234567", email=""),
    ])
    db.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return make_salon(db_session)


@pytest.fixture()
def call(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def turn_on(call):
    def _on(rate=18, number=NUMBER, days=0, status=200):
        day = str(localtime.today() + timedelta(days=days))
        answer = call("PUT", "/tax", {"starts_on": day, "rate": rate, "registration_number": number})
        assert answer.status_code == status, answer.text
        return answer.json()

    return _on


@pytest.fixture()
def sell(call, db_session, salon):
    service = str(db_session.query(Service).filter_by(salon_id=salon.id).one().id)

    def _sell(paid=1000, **more):
        payments = [{"method": "cash", "amount": paid}] if paid else []
        answer = call("POST", "/sales", {"services": [{"service_id": service}], "payments": payments, **more})
        assert answer.status_code == 201, answer.text
        return answer.json()

    return _sell


@pytest.fixture()
def owing(sell, db_session, salon):
    jane = str(db_session.query(ClientRecord).filter_by(salon_id=salon.id).one().id)
    return lambda paid: sell(paid, client_id=jane, rest_later=True)


def refund(call, sale, amount):
    answer = call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Unhappy"})
    assert answer.status_code == 201, answer.text
    return answer.json()


def rows(call, first=0, last=0):
    day = lambda n: localtime.today() + timedelta(days=n)
    answer = call("GET", f"/tax/receipts.csv?from_date={day(first)}&to_date={day(last)}")
    assert answer.status_code == 200, answer.text
    return list(csv.DictReader(io.StringIO(answer.text.lstrip("\ufeff"))))


def on_day(monkeypatch, days):
    """As if it were so many days later."""
    day = localtime.today() + timedelta(days=days)
    monkeypatch.setattr(localtime, "today", lambda: day)


def shown(sale):
    return sale["tax_rate"], sale["tax_number"], sale["tax"], sale["tax_back"]


def test_off_by_default(call, sell):
    assert call("GET", "/tax").json() == {"now": None, "entries": []}
    assert shown(sell()) == (0, "", 0, 0)
    assert rows(call) == []


def test_the_price_stays_and_includes_the_tax(turn_on, sell):
    assert turn_on()["now"] == {"starts_on": str(localtime.today()), "rate": 18, "registration_number": NUMBER}
    sale = sell()
    assert sale["total"] == 1000 and shown(sale) == (18, NUMBER, 152.54, 0)


@pytest.mark.parametrize("total,rate,expected", [
    ("118", "18", "18.00"), ("99.99", "18", "15.25"), ("0.03", "18", "0.00"), ("0.04", "18", "0.01"), ("0", "18", "0.00"),
    ("100.50", "100", "50.25"), ("1000", "2.5", "24.39"), ("0.01", "100", "0.01"),  # half a cent is rounded up
])
def test_rounding(total, rate, expected):
    assert tax.included(Decimal(total), Decimal(rate)) == Decimal(expected)


def test_tax_is_on_the_price_after_the_discount(turn_on, sell):
    turn_on()
    assert sell(820, discount_percent=18)["tax"] == 125.08
    assert sell(0, discount_percent=100)["tax"] == 0


def test_a_new_rate_leaves_old_receipts_alone(call, turn_on, sell):
    turn_on()
    old = sell()
    turn_on(20, "NEW 1")
    new = sell()
    turn_on(0, "")
    none = sell()

    assert shown(new) == (20, "NEW 1", 166.67, 0) and shown(none) == (0, "", 0, 0)
    saved = {sale["number"]: sale for sale in call("GET", "/sales").json()["sales"]}
    assert shown(saved[old["number"]]) == (18, NUMBER, 152.54, 0)
    assert shown(refund(call, old, 1000)) == (18, NUMBER, 152.54, 152.54)
    assert call("GET", "/tax").json()["now"] is None


def test_a_rate_starts_on_its_day(call, turn_on, sell, monkeypatch):
    turn_on()
    later = turn_on(20, days=3)
    assert later["now"]["rate"] == 18 and [entry["rate"] for entry in later["entries"]] == [20, 18]
    assert sell()["tax_rate"] == 18
    with monkeypatch.context() as patch:
        on_day(patch, 2)
        assert sell()["tax_rate"] == 18
    with monkeypatch.context() as patch:
        on_day(patch, 3)
        assert sell()["tax_rate"] == 20 and call("GET", "/tax").json()["now"]["rate"] == 20


def test_only_what_has_yet_to_start_can_be_removed(call, turn_on, monkeypatch):
    turn_on()
    turn_on(20, days=1)
    today, tomorrow = localtime.today(), localtime.today() + timedelta(days=1)
    assert call("DELETE", f"/tax/{today}").status_code == 409
    assert [entry["rate"] for entry in call("DELETE", f"/tax/{tomorrow}").json()["entries"]] == [18]
    assert call("DELETE", f"/tax/{tomorrow}").status_code == 404
    turn_on(20, days=-1, status=409)


def test_refunds_take_their_share_back_to_the_cent(call, turn_on, sell):
    turn_on()
    sale = sell()
    parts = [refund(call, sale, 333.33), refund(call, sale, 333.33), refund(call, sale, 333.34)]
    assert [part["tax_back"] for part in parts] == [50.85, 101.69, 152.54]
    assert [(row["Type"], row["Total with tax"], row["Without tax"], row["Tax"]) for row in rows(call)] == [
        ("Sale", "1000.00", "847.46", "152.54"), ("Refund", "-333.33", "-282.48", "-50.85"),
        ("Refund", "-333.33", "-282.49", "-50.84"), ("Refund", "-333.34", "-282.49", "-50.85"),
    ]


def test_part_owed_counts_in_full_and_ends_with_the_sale(call, turn_on, owing):
    turn_on()
    sale = owing(400)
    assert sale["tax"] == 152.54
    assert refund(call, sale, 100)["tax_back"] == 15.25
    ended = refund(call, sale, 300)  # all that was paid, so nothing is owed any more
    assert (ended["cancelled"], ended["tax_back"]) == (True, 152.54)
    assert [(row["Total with tax"], row["Without tax"], row["Tax"]) for row in rows(call)] == [
        ("1000.00", "847.46", "152.54"), ("-100.00", "-84.75", "-15.25"), ("-900.00", "-762.71", "-137.29"),
    ]


def test_a_debt_written_off_keeps_its_tax(call, turn_on, owing):
    turn_on()
    sale = owing(400)
    assert shown(call("POST", f"/sales/{sale['id']}/write-off", {"reason": "Moved away"}).json()) == (18, NUMBER, 152.54, 0)


def test_undoing_an_unpaid_sale_is_its_own_row(call, turn_on, owing):
    turn_on()
    sale = owing(0)
    assert call("POST", f"/sales/{sale['id']}/cancel", {"reason": "Mistake"}).json()["tax_back"] == 152.54
    assert [(row["Type"], row["Total with tax"], row["Tax"]) for row in rows(call)] == [
        ("Sale", "1000.00", "152.54"), ("Undone", "-1000.00", "-152.54"),
    ]


def test_the_export_uses_sri_lankan_days_and_keeps_a_month_as_it_was(call, turn_on, sell, db_session):
    sell()  # before the salon was registered, so not in it
    turn_on()
    sale = sell()
    row = db_session.get(Sale, uuid.UUID(sale["id"]))
    row.created_at = datetime.combine(localtime.today() - timedelta(days=1), time(0, 10), localtime.SALON_TZ)
    db_session.commit()
    before = rows(call, -1, -1)
    assert [(r["Day"], r["Time"], r["Receipt"], r["Tax rate (%)"], r["Tax registration number"]) for r in before] == [
        (str(localtime.today() - timedelta(days=1)), "00:10", "2", "18.00", NUMBER)
    ]
    refund(call, sale, 1000)

    assert rows(call, -1, -1) == before
    assert [r["Type"] for r in rows(call)] == ["Refund"]
    assert rows(call, -2, -2) == []


def test_a_package_is_taxed_when_sold_and_not_again(call, turn_on, db_session, salon):
    turn_on()
    service, jane = db_session.query(Service).one(), db_session.query(ClientRecord).one()
    package = Package(salon_id=salon.id, name="Five", service_id=service.id, price=4000, visits=5, valid_days=90)
    start = datetime.now(localtime.SALON_TZ) - timedelta(hours=1)
    booking = Booking(
        salon_id=salon.id, service_id=service.id, customer_name="Jane", customer_phone="0771234567", customer_email="jane@example.com",
        gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status="completed", client_record_id=jane.id,
    )
    db_session.add_all([package, booking])
    db_session.commit()
    sold = call("POST", f"/clients/{jane.id}/packages", {"request_id": str(uuid.uuid4()), "package_id": str(package.id), "method": "cash"})
    assert sold.status_code == 201, sold.text
    assert sold.json()["tax"] == 610.17

    used = call("GET", f"/sales/offers/{booking.id}").json()["packages"][0]["id"]
    visit = call("POST", "/sales", {"booking_id": str(booking.id), "used_package_id": used, "payments": []})
    assert visit.status_code == 201, visit.text
    assert (visit.json()["total"], visit.json()["tax"]) == (0, 0)


def test_the_emailed_receipt_shows_it(call, turn_on, db_session, salon, outbox):
    start = datetime.now(localtime.SALON_TZ) - timedelta(hours=1)
    booking = Booking(
        salon_id=salon.id, service_id=db_session.query(Service).one().id, customer_name="Jane", customer_phone="0771234567",
        customer_email="jane@example.com", gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status="completed",
    )
    db_session.add(booking)
    db_session.commit()
    turn_on()
    sale = call("POST", "/sales", {"booking_id": str(booking.id), "payments": [{"method": "cash", "amount": 1000}]}).json()
    refund(call, sale, 500)
    outbox.clear()
    assert call("POST", f"/sales/{sale['id']}/email").json()["email_sent"]
    messages.send_due()

    text = str(outbox)
    for part in ("Tax in the total (18%)", "Rs. 152.54", "Tax in the refund", "Rs. 76.27", "Tax registration number", NUMBER):
        assert part in text


@pytest.mark.parametrize("wrong", [
    {"rate": -1}, {"rate": 101}, {"rate": 18.123}, {"rate": "x"}, {"registration_number": ""}, {"registration_number": "   "},
    {"registration_number": "1" * 31}, {"registration_number": "=1+1"}, {"registration_number": "1\n2"}, {"starts_on": "soon"},
])
def test_wrong_settings_are_refused(call, db_session, wrong):
    good = {"starts_on": str(localtime.today()), "rate": 18, "registration_number": NUMBER}
    assert call("PUT", "/tax", {**good, **wrong}).status_code == 422
    assert db_session.query(TaxSetting).count() == 0


def test_only_owners_change_it_and_salons_are_apart(client, call, turn_on, sell, db_session, salon):
    turn_on()
    sell()
    other = make_salon(db_session, "two")
    ask = lambda token, method="GET", path="", body=None: client.request(
        method, f"/dashboard/tax{path}", json=body, headers={"Authorization": f"Bearer {token}"}
    )
    change = {"starts_on": str(localtime.today()), "rate": 1, "registration_number": "x"}

    assert ask(member_token(salon, "manager")).json()["now"]["rate"] == 18
    assert ask(member_token(salon, "manager"), "PUT", body=change).status_code == 403
    assert ask(member_token(salon, "stylist")).status_code == 403
    assert ask(owner_token(other)).json() == {"now": None, "entries": []}
    assert ask(owner_token(other), "PUT", body=change).status_code == 200
    assert len(ask(owner_token(other), path="/receipts.csv").text.splitlines()) == 1
    assert call("GET", "/tax").json()["now"]["rate"] == 18


def test_changes_are_logged(turn_on, db_session):
    turn_on()
    turn_on()  # nothing new
    turn_on(20)
    entries = db_session.query(AuditEntry).filter_by(action="tax.changed").order_by(AuditEntry.id).all()
    assert [entry.changes for entry in entries] == [
        {"rate": ["", "18.00"], "registration_number": ["", NUMBER]}, {"rate": ["18.00", "20.00"]},
    ]
