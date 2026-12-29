"""CBZ-053: what the salon is paid is stored and always balances."""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import AuditEntry, Booking, Payment, Sale, Salon, Service, Staff
from tests.conftest import owner_token


def _make(db_session, slug, price="1000"):
    salon = Salon(slug=slug, name=f"Salon {slug}", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add(Service(salon_id=salon.id, name="Cut", category="hair", price=price, duration_minutes=30))
    db_session.add(Staff(salon_id=salon.id, name="Amal", bio=""))
    db_session.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return _make(db_session, "one")


@pytest.fixture()
def visit(db_session, salon):
    def _visit(price="1000", status="completed", email="jane@example.com"):
        start = datetime.now(timezone.utc) - timedelta(hours=2)
        booking = Booking(
            salon_id=salon.id, service_id=db_session.query(Service).filter_by(salon_id=salon.id).one().id, customer_name="Jane Perera",
            customer_phone="0771234567", customer_email=email, gender="female", scheduled_at=start,
            ends_at=start + timedelta(minutes=30), price=price, status=status,
            staff_id=None,
        )
        db_session.add(booking)
        db_session.commit()
        return booking

    return _visit


@pytest.fixture()
def call(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path="", body=None: client.request(method, f"/dashboard/sales{path}", json=body, headers=headers)


@pytest.fixture()
def pay(call):
    def _pay(booking, *amounts, **body):
        payments = [{"method": method, "amount": amount} for method, amount in amounts]
        return call("POST", body={"booking_id": str(booking.id), "payments": payments, **body})

    return _pay


def test_split_payment_with_extras_and_discount(pay, visit, call, db_session):
    saved = pay(
        visit(), ("cash", "500.50"), ("card", "749.50"),
        extras=[{"name": "Long hair", "price": "300"}], discount_amount="50", discount_reason="Regular",
    )
    assert saved.status_code == 201
    sale = saved.json()
    assert (sale["number"], sale["subtotal"], sale["discount"], sale["total"]) == (1, 1300, 50, 1250)
    assert [(item["name"], item["amount"]) for item in sale["lines"]] == [("Cut", 1000), ("Long hair", 300)]
    period = call("GET").json()
    assert (period["taken"], period["refunded"], len(period["sales"])) == (1250, 0, 1)
    assert period["methods"] == [
        {"method": "card", "taken": 749.5, "refunded": 0}, {"method": "cash", "taken": 500.5, "refunded": 0},
    ]
    entry = db_session.query(AuditEntry).one()
    assert (entry.action, entry.target) == ("sale.recorded", "Receipt 1") and "Jane" not in str(entry.changes)


@pytest.mark.parametrize(
    ("price", "percent", "discount", "total"),
    [("999.99", 10, 100.00, 899.99), ("0.05", 50, 0.03, 0.02), ("333.33", 33, 110.00, 223.33), ("1000", 100, 1000, 0)],
)
def test_percentages_round_to_the_cent(pay, visit, price, percent, discount, total):
    paid = [("cash", str(total))] if total else []
    sale = pay(visit(price=price), *paid, discount_percent=percent).json()
    assert (sale["discount"], sale["total"]) == (discount, total)


@pytest.mark.parametrize("amounts", [[], [("cash", "999.99")], [("cash", "1000.01")], [("cash", "600"), ("card", "600")]])
def test_payments_must_match_the_total(pay, visit, db_session, amounts):
    answer = pay(visit(), *amounts)
    assert answer.status_code == 422 and "the total is Rs. 1,000.00" in answer.json()["detail"]
    assert db_session.query(Sale).count() == 0


@pytest.mark.parametrize(
    "bad",
    [
        {"discount_amount": "1000.01"}, {"discount_amount": "-1"}, {"discount_percent": 101}, {"discount_amount": "1", "discount_percent": 1},
        {"discount_amount": "0.001"}, {"payments": [{"method": "gold", "amount": "1000"}]}, {"payments": [{"method": "cash", "amount": "0"}]},
        {"extras": [{"name": "Refund", "price": "-100"}]}, {"extras": [{"name": " ", "price": "1"}]},
    ],
)
def test_bad_input(pay, visit, bad):
    assert pay(visit(), ("cash", "1000"), **bad).status_code == 422


def test_paid_once(pay, visit, db_session):
    booking = visit()
    assert [pay(booking, ("cash", "1000")).status_code for _ in range(2)] == [201, 409]
    assert db_session.query(Payment).count() == 1


@pytest.mark.parametrize("status", ["pending", "cancelled", "no_show"])
def test_only_agreed_bookings_are_paid(pay, visit, status):
    assert pay(visit(status=status), ("cash", "1000")).status_code == 409


def test_refunds_never_exceed_what_was_paid(pay, visit, call):
    booking = visit()
    sale = pay(booking, ("card", "1000")).json()
    refund = lambda amount: call("POST", f"/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Unhappy"})
    assert refund("400").json()["refunded"] == 400
    assert refund("600.01").status_code == 409
    assert pay(booking, ("cash", "1000")).status_code == 409  # still partly paid
    assert refund("600").json()["refunded"] == 1000
    assert refund("0.01").status_code == 409

    period = call("GET").json()
    assert (period["taken"], period["refunded"]) == (1000, 1000)
    # A mistake is put right by a full refund and a new receipt.
    assert pay(booking, ("cash", "1000")).json()["number"] == 2
    assert [s["number"] for s in call("GET", f"?booking_id={booking.id}").json()["sales"]] == [2, 1]


def test_refund_needs_a_reason(pay, visit, call):
    sale = pay(visit(), ("cash", "1000")).json()
    assert call("POST", f"/{sale['id']}/refunds", {"method": "cash", "amount": "1", "reason": " "}).status_code == 422


def test_money_counts_on_the_day_it_moved(pay, visit, call, db_session):
    sale = pay(visit(), ("cash", "1000")).json()
    # 19:00 UTC is already the next day in Sri Lanka.
    late = datetime(2026, 6, 1, 19, 0, tzinfo=timezone.utc)
    db_session.query(Sale).update({"created_at": late})
    db_session.query(Payment).update({"created_at": late})
    db_session.commit()
    call("POST", f"/{sale['id']}/refunds", {"method": "cash", "amount": "100", "reason": "Unhappy"})
    taken = lambda days: (lambda p: (p["taken"], p["refunded"], len(p["sales"])))(call("GET", days).json())
    assert taken("?from_date=2026-06-01") == (0, 0, 0)
    assert taken("?from_date=2026-06-02") == (1000, 0, 1)
    assert taken("") == (0, 100, 0)
    assert call("GET", "?from_date=2026-06-02&to_date=2026-06-01").status_code == 422


def test_other_salons_see_and_change_nothing(client, pay, visit, db_session):
    booking = visit()
    sale = pay(booking, ("cash", "1000")).json()
    other = {"Authorization": f"Bearer {owner_token(_make(db_session, 'two'))}"}
    assert client.get(f"/dashboard/sales?booking_id={booking.id}", headers=other).json()["sales"] == []
    refund = {"method": "cash", "amount": "1", "reason": "x"}
    assert client.post(f"/dashboard/sales/{sale['id']}/refunds", json=refund, headers=other).status_code == 404
    assert client.post(f"/dashboard/sales/{sale['id']}/email", headers=other).status_code == 404
    body = {"booking_id": str(booking.id), "payments": [{"method": "cash", "amount": "1000"}]}
    assert client.post("/dashboard/sales", json=body, headers=other).status_code == 404


def test_receipt_by_email(pay, visit, call, outbox):
    sale = pay(visit(), ("cash", "900"), discount_amount="100").json()
    assert call("POST", f"/{sale['id']}/email").json() == {"email_sent": True}
    assert outbox[-1]["to"] == "jane@example.com" and "Rs. 900.00" in outbox[-1]["text"]
    nameless = pay(visit(email=""), ("cash", "1000")).json()
    assert call("POST", f"/{nameless['id']}/email").status_code == 409


def test_the_database_refuses_a_sale_that_does_not_balance(db_session, salon):
    db_session.add(Sale(salon_id=salon.id, number=1, customer_name="x", subtotal=Decimal(100), discount=Decimal(10), total=Decimal(100)))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_unknown_booking(call):
    assert call("POST", body={"booking_id": str(uuid.uuid4()), "payments": []}).status_code == 404
