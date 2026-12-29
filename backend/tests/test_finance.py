"""CBZ-057 and CBZ-058: expenses, cash flow and commission."""

from datetime import datetime, timedelta, timezone

import pytest

from app import localtime
from app.models import AuditEntry, Booking, Payment, Product, Sale, Salon, Service, Staff
from tests.conftest import owner_token

TODAY = localtime.today().isoformat()


def _make(db_session, slug):
    salon = Salon(slug=slug, name=slug, category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add_all([
        Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30),
        Staff(salon_id=salon.id, name="Amal", bio=""), Staff(salon_id=salon.id, name="Nadeesha", bio=""),
        Product(salon_id=salon.id, name="Shampoo", price=500, stock=10),
    ])
    db_session.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return _make(db_session, "one")


@pytest.fixture()
def call(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def rate(call, db_session):
    def _rate(name, percent):
        kind, model = ("services", Service) if name == "Cut" else ("staff", Staff)
        row = db_session.query(model).filter_by(name=name).first()
        assert call("PUT", f"/commission/rates/{kind}/{row.id}", {"percent": percent}).status_code == 204

    return _rate


@pytest.fixture()
def sell(call, db_session, salon):
    def _sell(staff, price="1000", total=None, **more):
        start = datetime.now(timezone.utc) - timedelta(hours=1)
        member = db_session.query(Staff).filter_by(name=staff, salon_id=salon.id).one() if staff else None
        booking = Booking(
            salon_id=salon.id, service_id=db_session.query(Service).filter_by(salon_id=salon.id).one().id,
            staff_id=member and member.id, customer_name="Jane", customer_phone="0771234567", customer_email="", gender="female",
            scheduled_at=start - timedelta(hours=db_session.query(Booking).count()), ends_at=start + timedelta(minutes=30),
            price=price, status="completed",
        )
        db_session.add(booking)
        db_session.commit()
        answer = call("POST", "/sales", {"booking_id": str(booking.id), "payments": [{"method": "cash", "amount": total or price}], **more})
        assert answer.status_code == 201, answer.json()
        return answer.json()

    return _sell


def _refund(call, sale, amount):
    assert call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "x"}).status_code == 201


def test_cash_flow_is_income_less_expenses(call, sell):
    _refund(call, sell("Amal"), "100")
    for category, amount, day in [("rent", "300.10", TODAY), ("supplies", "50.20", TODAY), ("rent", "0.05", TODAY), ("other", "999", "2026-01-05")]:
        assert call("POST", "/expenses", {"day": day, "category": category, "amount": amount}).status_code == 201
    flow = call("GET", "/expenses").json()
    assert (flow["income"], flow["spent"], flow["left"], len(flow["expenses"])) == (900, 350.35, 549.65, 3)
    assert flow["categories"] == [{"category": "rent", "amount": 300.15}, {"category": "supplies", "amount": 50.2}]
    assert call("GET", "/expenses?from_date=2026-01-01&to_date=2026-01-31").json()["left"] == -999


def test_expenses_are_changed_and_deleted_with_a_trace(call, db_session):
    expense = call("POST", "/expenses", {"day": TODAY, "category": "rent", "amount": "10"}).json()
    path = f"/expenses/{expense['id']}"
    assert call("PUT", path, {"day": TODAY, "category": "rent", "amount": "12.50", "description": "December"}).json()["amount"] == 12.5
    assert call("DELETE", path).status_code == 204
    assert call("GET", "/expenses").json()["expenses"] == []
    entries = {e.action: e.changes for e in db_session.query(AuditEntry)}
    assert entries["expense.changed"]["amount"] == ["10.00", "12.50"] and entries["expense.deleted"] == {"amount": ["12.50", ""]}


@pytest.mark.parametrize("bad", [{"amount": "0"}, {"amount": "1.001"}, {"category": "bribes"}, {"day": "1999-12-31"}])
def test_bad_expenses(call, bad):
    assert call("POST", "/expenses", {"day": TODAY, "category": "rent", "amount": "1", **bad}).status_code == 422


@pytest.mark.parametrize("days", ["?from_date=2026-01-02&to_date=2026-01-01", "?from_date=2024-01-01&to_date=2026-01-01", "?from_date=0001-01-01"])
def test_periods_have_limits(call, days):
    assert {call("GET", f"/{path}{days}").status_code for path in ("expenses", "commission", "sales")} == {422}


def _due(call, days=""):
    return {row["name"]: (row["earned"], row["taken_back"], row["due"]) for row in call("GET", f"/commission{days}").json()}


def test_commission_of_the_stylist_on_what_was_paid(call, rate, sell, db_session):
    rate("Amal", "10")
    shampoo = str(db_session.query(Product).one().id)
    # 1000 and an extra of 500, less 20%, earn on 1200. The shampoo earns nothing.
    sell("Amal", total="1600", extras=[{"name": "Long hair", "price": "500"}], products=[{"product_id": shampoo, "quantity": 1}], discount_percent=20)
    sell("Nadeesha")
    sell(None)
    assert _due(call) == {"Amal": (120, 0, 120), "Nadeesha": (0, 0, 0)}


def test_the_rate_of_a_service_comes_first(call, rate, sell):
    rate("Amal", "10")
    rate("Cut", "0")
    sell("Amal")
    rate("Cut", None)
    sell("Amal")
    assert _due(call) == {"Amal": (100, 0, 100)}


def test_a_new_rate_changes_nothing_in_the_past(call, rate, sell):
    rate("Amal", "10")
    sell("Amal")
    rate("Amal", "50")
    assert _due(call) == {"Amal": (100, 0, 100)}
    sell("Amal")
    assert _due(call) == {"Amal": (600, 0, 600)}


def test_refunds_take_commission_back_on_their_own_day(call, rate, sell, db_session):
    rate("Amal", "33.33")
    sale = sell("Amal", price="100")  # 33.33 earned
    past = datetime(2026, 6, 2, 6, tzinfo=timezone.utc)
    db_session.query(Sale).update({"created_at": past})
    db_session.query(Payment).update({"created_at": past})
    db_session.commit()
    for amount in ("33.33", "33.33", "33.34"):
        _refund(call, sale, amount)
    assert _due(call, "?from_date=2026-06-02") == {"Amal": (33.33, 0, 33.33)}
    assert _due(call) == {"Amal": (0, 33.33, -33.33)}


def test_rates_stay_with_owners(call, client, salon, rate):
    rate("Amal", "12.5")
    assert [s["percent"] for s in call("GET", "/commission/rates").json()["staff"]] == [12.5, 0]
    assert "commission" not in client.get(f"/salons/{salon.slug}").text
    assert "commission" not in call("GET", "/staff").text + call("GET", "/services").text


def test_other_salons_see_nothing(client, call, rate, sell, db_session):
    rate("Amal", "10")
    sell("Amal")
    expense = call("POST", "/expenses", {"day": TODAY, "category": "rent", "amount": "10"}).json()
    staff = call("GET", "/commission/rates").json()["staff"][0]["id"]
    other = {"Authorization": f"Bearer {owner_token(_make(db_session, 'two'))}"}
    flow = client.get("/dashboard/expenses", headers=other).json()
    assert (flow["income"], flow["spent"]) == (0, 0) and client.get("/dashboard/commission", headers=other).json() == []
    body = {"day": TODAY, "category": "rent", "amount": "1"}
    assert client.put(f"/dashboard/expenses/{expense['id']}", json=body, headers=other).status_code == 404
    assert client.delete(f"/dashboard/expenses/{expense['id']}", headers=other).status_code == 404
    assert client.put(f"/dashboard/commission/rates/staff/{staff}", json={"percent": 1}, headers=other).status_code == 404
