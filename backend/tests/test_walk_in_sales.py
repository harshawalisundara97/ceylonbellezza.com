"""CBZ-126: a walk-in is paid in one step, each service with its stylist."""

import uuid
from decimal import Decimal

import pytest

from app import localtime
from app.models import Booking, Payment, RefundCommission, Salon, Service, Staff
from tests.conftest import owner_token


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    cut = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    facial = Service(salon_id=salon.id, name="Facial", category="skin", price=3000, duration_minutes=60)
    db_session.add_all([
        cut, facial,
        Staff(salon_id=salon.id, name="Amal", bio="", services=[cut], commission_percent=10),
        Staff(salon_id=salon.id, name="Nadeesha", bio="", services=[facial], commission_percent=20),
    ])
    db_session.commit()
    return salon


@pytest.fixture()
def ids(db_session, salon):
    return {row.name: str(row.id) for model in (Service, Staff) for row in db_session.query(model).filter_by(salon_id=salon.id)}


@pytest.fixture()
def call(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def sell(call, ids):
    def _sell(*services, paid, **more):
        chosen = [{"service_id": ids[s], "staff_id": ids[who] if who else None, "extras": extras} for s, who, extras in services]
        return call("POST", "/sales", {"services": chosen, "payments": [{"method": "cash", "amount": paid}] if paid else [], **more})

    return _sell


CUT, FACIAL = ("Cut", "Amal", []), ("Facial", "Nadeesha", [])


def earned(call):
    return {row["name"]: (row["sales"], row["earned"], row["taken_back"]) for row in call("GET", "/commission").json()}


def test_two_services_with_two_stylists_in_one_sale(call, sell, db_session):
    sale = sell(CUT, FACIAL, paid=4000, customer_name="Ruwan")

    assert sale.status_code == 201, sale.text
    assert [(i["kind"], i["name"], i["amount"]) for i in sale.json()["lines"]] == [("service", "Cut", 1000), ("service", "Facial", 3000)]
    assert sale.json()["customer_name"] == "Ruwan" and db_session.query(Booking).count() == 0
    assert earned(call) == {"Amal": (1, 100, 0), "Nadeesha": (1, 600, 0)}


def test_an_extra_goes_with_its_service(call, sell):
    sale = sell(("Cut", "Amal", [{"name": "Long hair", "price": 500}]), FACIAL, paid=4500)

    assert [i["name"] for i in sale.json()["lines"]] == ["Cut", "Long hair", "Facial"]
    assert earned(call) == {"Amal": (1, 150, 0), "Nadeesha": (1, 600, 0)}


def test_a_discount_is_shared(call, sell):
    assert sell(CUT, FACIAL, paid=2000, discount_percent=50).status_code == 201
    assert earned(call) == {"Amal": (1, 50, 0), "Nadeesha": (1, 300, 0)}


def test_each_stylist_gives_back_only_their_own_part(call, sell, db_session):
    sale = sell(CUT, FACIAL, paid=4000).json()
    refund = lambda amount: call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Unhappy"})

    assert refund(1000).status_code == 201
    assert earned(call) == {"Amal": (1, 100, 25), "Nadeesha": (1, 600, 150)}
    assert refund(3000).status_code == 201
    assert earned(call) == {"Amal": (1, 100, 100), "Nadeesha": (1, 600, 600)}
    for payment in db_session.query(Payment).filter_by(kind="refund"):
        parts = db_session.query(RefundCommission).filter_by(payment_id=payment.id)
        assert sum(part.amount for part in parts) == payment.commission


def test_odd_cents_never_take_back_more_than_was_given(call, sell):
    sale = sell(CUT, FACIAL, paid="3999.99", discount_amount="0.01").json()
    for amount in ("1333.33", "1333.33", "1333.33"):
        assert call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "x"}).status_code == 201

    assert all(given == back for _, given, back in earned(call).values())


def test_reports_count_the_visit_once(call, sell):
    sell(CUT, FACIAL, paid=4000)
    report = call("GET", "/reports").json()

    assert report["statuses"]["completed"] == 1 and report["walk_ins"] == 1
    assert (report["value"], report["taken"]) == (4000, 4000)
    assert {r["name"]: (r["booked"], r["completed"], r["value"]) for r in report["services"]} == {"Cut": (1, 1, 1000), "Facial": (1, 1, 3000)}
    assert {r["name"]: (r["completed"], r["value"]) for r in report["staff"]} == {"Amal": (1, 1000), "Nadeesha": (1, 3000)}
    today = next(d for d in report["days"] if d["day"] == str(localtime.today()))
    assert (today["booked"], today["value"]) == (1, 4000)


def test_extras_are_left_out_of_the_value_as_for_bookings(call, sell):
    sell(("Cut", "Amal", [{"name": "Long hair", "price": 500}]), paid=1500)
    report = call("GET", "/reports").json()

    assert report["value"] == report["services"][0]["value"] == report["staff"][0]["value"] == 1000
    assert report["taken"] == 1500


def test_a_service_that_was_sold_cannot_be_deleted(call, sell, ids):
    sell(CUT, paid=1000)

    assert call("DELETE", f"/services/{ids['Cut']}").status_code == 409
    assert call("DELETE", f"/services/{ids['Facial']}").status_code == 204


def test_one_stylist_doing_two_things_is_one_visit_for_them(call, sell):
    sell(CUT, CUT, paid=2000)
    report = call("GET", "/reports").json()

    assert [(r["completed"], r["value"]) for r in report["staff"]] == [(1, 2000)]
    assert earned(call) == {"Amal": (1, 200, 0)}


def test_a_sale_refunded_in_full_is_no_visit(call, sell):
    sale = sell(CUT, paid=1000).json()
    call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": 1000, "reason": "Mistake"})
    report = call("GET", "/reports").json()

    assert (report["walk_ins"], report["statuses"]["completed"], report["value"]) == (0, 0, 0)
    assert (report["taken"], report["refunded"]) == (1000, 1000)


def test_products_alone_are_not_a_visit(call, db_session, salon):
    from app.models import Product

    product = Product(salon_id=salon.id, name="Shampoo", price=Decimal(500), stock=5)
    db_session.add(product)
    db_session.commit()
    assert call("POST", "/sales", {"products": [{"product_id": str(product.id), "quantity": 1}], "payments": [{"method": "cash", "amount": 500}]}).status_code == 201

    assert call("GET", "/reports").json()["walk_ins"] == 0


def test_without_a_stylist(call, sell):
    assert sell(("Cut", None, []), paid=1000).status_code == 201
    assert earned(call) == {}
    assert [(r["id"], r["completed"]) for r in call("GET", "/reports").json()["staff"]] == [(None, 1)]


def test_what_cannot_be_sold(client, call, sell, ids, db_session, salon):
    assert sell(("Cut", "Nadeesha", []), paid=1000).status_code == 422  # she doesn't do cuts
    assert sell(CUT, paid=900).status_code == 422  # doesn't add up
    other = Salon(slug="two", name="Two", category="unisex", address="x", city="Galle")
    db_session.add(other)
    db_session.flush()
    theirs = Service(salon_id=other.id, name="Theirs", category="hair", price=1000, duration_minutes=30)
    db_session.add(theirs)
    db_session.query(Service).filter_by(name="Facial").one().archived = True
    db_session.commit()
    ids["Theirs"] = str(theirs.id)
    assert sell(("Theirs", None, []), paid=1000).status_code == 422
    assert sell(FACIAL, paid=3000).status_code == 422
    assert sell(CUT, paid=1000, booking_id=str(uuid.uuid4())).status_code == 422
    assert call("GET", "/sales").json()["sales"] == []


def test_sending_it_twice_sells_once(call, sell):
    request = str(uuid.uuid4())
    first, second = (sell(CUT, paid=1000, request_id=request).json() for _ in range(2))

    assert first["id"] == second["id"] and call("GET", "/reports").json()["walk_ins"] == 1


def test_a_stylist_with_sales_cannot_be_deleted(call, sell, ids):
    sell(CUT, paid=1000)

    assert call("DELETE", f"/staff/{ids['Amal']}").status_code == 409
    assert call("DELETE", f"/staff/{ids['Nadeesha']}").status_code == 204
    assert earned(call) == {"Amal": (1, 100, 0)}
