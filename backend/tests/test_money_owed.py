"""CBZ-127: a known client can leave part of a sale owing. Commission is earned when it is sold, whatever has been paid."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Booking, ClientRecord, Product, Sale, Salon, Service, Staff
from tests.conftest import owner_token, TestSessionLocal


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    cut = Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30)
    db_session.add_all([
        cut, Staff(salon_id=salon.id, name="Amal", bio="", services=[cut], commission_percent=10),
        ClientRecord(salon_id=salon.id, name="Jane Perera", phone="0771234567", email=""),
        Product(salon_id=salon.id, name="Shampoo", price=500, stock=5),
    ])
    db_session.commit()
    return salon


@pytest.fixture()
def jane(db_session, salon):
    return str(db_session.query(ClientRecord).filter_by(salon_id=salon.id).one().id)


@pytest.fixture()
def call(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def sell(call, db_session, salon, jane):
    chosen = {
        "service_id": str(db_session.query(Service).filter_by(salon_id=salon.id).one().id),
        "staff_id": str(db_session.query(Staff).filter_by(salon_id=salon.id).one().id),
    }

    def _sell(paid, method="cash", **more):
        payments = [{"method": method, "amount": paid}] if paid else []
        return call("POST", "/sales", {"services": [chosen], "client_id": jane, "rest_later": True, "payments": payments, **more})

    return _sell


def add(call, sale, amount, method="cash", **more):
    return call("POST", f"/sales/{sale['id']}/payments", {"method": method, "amount": amount, **more})


def refund(call, sale, amount, **more):
    return call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Unhappy", **more})


def due(call):
    return sum(row["due"] for row in call("GET", "/commission").json())


def test_paid_in_parts(call, sell, jane):
    sale = sell(400)
    assert sale.status_code == 201, sale.text
    sale = sale.json()
    assert (sale["total"], sale["paid"], sale["owed"], sale["customer_name"]) == (1000, 400, 600, "Jane Perera")
    owing = call("GET", "/sales/owed").json()
    assert owing["total"] == 600
    assert [(r["client_id"], r["phone"], r["days"], r["sale"]["number"]) for r in owing["sales"]] == [(jane, "0771234567", 0, 1)]

    assert add(call, sale, 250, "card").json()["owed"] == 350
    assert add(call, sale, 350).json()["owed"] == 0
    assert call("GET", "/sales/owed").json() == {"total": 0, "sales": []}
    assert call("GET", "/sales").json()["taken"] == 1000


def test_nothing_paid_yet(call, sell):
    assert sell(0).json()["owed"] == 1000


def test_someone_unknown_cannot_owe(call, sell, db_session, client):
    assert sell(400, client_id=None, customer_name="Somebody").status_code == 422
    assert sell(400, client_id=str(uuid.uuid4())).status_code == 404
    other = Salon(slug="two", name="Two", category="unisex", address="x", city="Galle")
    db_session.add(other)
    db_session.flush()
    theirs = ClientRecord(salon_id=other.id, name="Theirs", phone="1", email="")
    db_session.add(theirs)
    db_session.commit()
    assert sell(400, client_id=str(theirs.id)).status_code == 404
    assert db_session.query(Sale).count() == 0


def test_a_mistake_in_the_amount_is_not_taken_for_a_debt(sell):
    assert sell(400, rest_later=False).status_code == 422
    assert sell(1001).status_code == 422


def test_overpaid_later(call, sell):
    sale = sell(400).json()
    assert add(call, sale, 600.01).status_code == 409
    assert add(call, sale, 600).status_code == 201
    assert add(call, sale, 1).status_code == 409


def test_the_same_payment_sent_twice_counts_once(call, sell):
    sale, request = sell(400).json(), str(uuid.uuid4())
    assert add(call, sale, 100, request_id=request).json()["owed"] == 500
    assert add(call, sale, 100, request_id=request).json()["owed"] == 500


def test_two_payments_at_once(call, sell, salon, db_session):
    def own_session():
        with TestSessionLocal() as session:
            yield session

    sale, headers = sell(400).json(), {"Authorization": f"Bearer {owner_token(salon)}"}
    db_session.commit()
    shared = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = own_session

    def pay(_):
        return TestClient(app).post(f"/dashboard/sales/{sale['id']}/payments", json={"method": "cash", "amount": 600}, headers=headers)

    with ThreadPoolExecutor(2) as pool:
        assert sorted(answer.status_code for answer in pool.map(pay, range(2))) == [201, 409]
    app.dependency_overrides[get_db] = shared
    db_session.expire_all()
    assert call("GET", "/sales").json()["taken"] == 1000


def test_commission_is_earned_in_full_when_sold(call, sell):
    sale = sell(400).json()
    assert due(call) == 100
    add(call, sale, 600)
    assert due(call) == 100


def test_refund_of_a_part_paid_sale(call, sell):
    sale = sell(400).json()
    assert refund(call, sale, 401).status_code == 409  # never more than was paid
    part = refund(call, sale, 100).json()
    assert (part["owed"], part["cancelled"]) == (600, False)  # what is given back is not owed again
    assert due(call) == 90
    rest = refund(call, sale, 300).json()
    assert (rest["owed"], rest["cancelled"]) == (0, True)  # everything given back ends the sale
    assert due(call) == 0
    assert add(call, sale, 1).status_code == 409


def test_undoing_a_sale_nobody_paid(call, sell, db_session):
    product = db_session.query(Product).one()
    sale = sell(0, products=[{"product_id": str(product.id), "quantity": 2}]).json()
    undone = call("POST", f"/sales/{sale['id']}/cancel", {"reason": "Mistake", "restock": True}).json()
    assert (undone["owed"], undone["cancelled"]) == (0, True)
    db_session.refresh(product)
    assert product.stock == 5 and due(call) == 0
    part = sell(400).json()
    assert call("POST", f"/sales/{part['id']}/cancel", {"reason": "x"}).status_code == 409  # refund it instead


def test_a_debt_that_will_not_be_paid(call, sell):
    sale = sell(400).json()
    written = call("POST", f"/sales/{sale['id']}/write-off", {"reason": "Moved away"}).json()
    assert (written["owed"], written["written_off"], written["cancelled"]) == (0, 600, False)
    assert call("GET", "/sales/owed").json()["sales"] == [] and due(call) == 100  # the stylist did the work
    assert call("POST", f"/sales/{sale['id']}/write-off", {"reason": "x"}).status_code == 409
    assert add(call, sale, 1).status_code == 409


def test_a_booking_knows_its_client(call, db_session, salon):
    from datetime import datetime, timezone

    start = datetime.now(timezone.utc) - timedelta(hours=2)
    booking = Booking(
        salon_id=salon.id, service_id=db_session.query(Service).one().id, customer_name="Nimal", customer_phone="0719999999",
        customer_email="", gender="male", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status="completed",
    )
    db_session.add(booking)
    db_session.commit()
    sale = call("POST", "/sales", {"booking_id": str(booking.id), "rest_later": True, "payments": []})
    assert sale.status_code == 201, sale.text
    assert call("GET", "/sales/owed").json()["sales"][0]["phone"] == "0719999999"


def test_oldest_debts_come_first_with_their_age(call, sell, db_session):
    first, second = sell(400).json(), sell(900).json()
    old = db_session.get(Sale, uuid.UUID(second["id"]))
    old.created_at -= timedelta(days=45)
    db_session.commit()
    assert [(r["sale"]["id"], r["days"]) for r in call("GET", "/sales/owed").json()["sales"]] == [(second["id"], 45), (first["id"], 0)]


def test_later_cash_goes_into_todays_drawer(call, sell):
    sale = sell(400).json()
    call("POST", "/cash/open", {"opening": 100})
    add(call, sale, 600)
    assert call("GET", "/cash").json()["open"]["expected"] == 700


def test_merging_and_erasing_the_client(call, sell, db_session, salon, jane):
    sale = sell(400).json()
    assert call("GET", f"/clients/{jane}/export").json()["sales"][0]["owed"] == 600
    other = ClientRecord(salon_id=salon.id, name="Jane P", phone="0771234567", email="")
    db_session.add(other)
    db_session.commit()
    kept = str(other.id)
    assert call("POST", f"/clients/{kept}/merge", {"other_id": jane}).status_code == 200
    assert call("GET", "/sales/owed").json()["sales"][0]["client_id"] == kept

    assert call("DELETE", f"/clients/{kept}").status_code == 204
    row = call("GET", "/sales/owed").json()["sales"][0]
    assert (row["client_id"], row["phone"], row["sale"]["customer_name"], row["sale"]["id"]) == (None, "", "Deleted client", sale["id"])
