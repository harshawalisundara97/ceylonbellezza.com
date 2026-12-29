"""CBZ-055: products are sold from stock, and never more than there are."""

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import AuditEntry, Product, Sale, Salon
from tests.conftest import TestSessionLocal, owner_token


def _salon(db_session, slug):
    salon = Salon(slug=slug, name=slug, category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return _salon(db_session, "one")


@pytest.fixture()
def headers(salon):
    return {"Authorization": f"Bearer {owner_token(salon)}"}


@pytest.fixture()
def call(client, headers):
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def product(call):
    return call("POST", "/products", {"name": "Shampoo", "price": "1250.50", "stock": 5, "low_stock_at": 2}).json()


@pytest.fixture()
def own_sessions(client):
    """A session for each request, closed after it, as in the real app. The shared one would show unsaved changes."""

    def own_session():
        with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = own_session


def _sale(product, quantity, amount, **more):
    return {"products": [{"product_id": product["id"], "quantity": quantity}], "payments": [{"method": "cash", "amount": amount}], **more}


def _stock(call):
    return call("GET", "/products").json()[0]["stock"]


def test_a_sale_lowers_the_stock_until_it_is_low(call, product):
    assert (product["stock"], product["low"]) == (5, False)
    sale = call("POST", "/sales", _sale(product, 3, "3751.50", customer_name="Jane")).json()
    assert (sale["total"], sale["booking_id"], sale["customer_name"]) == (3751.5, None, "Jane")
    assert [(item["kind"], item["quantity"], item["amount"]) for item in sale["lines"]] == [("product", 3, 3751.5)]
    left = call("GET", "/products").json()[0]
    assert (left["stock"], left["low"]) == (2, True)
    too_many = call("POST", "/sales", _sale(product, 3, "3751.50"))
    assert too_many.status_code == 409 and "only 2 of Shampoo" in too_many.json()["detail"]


def test_a_refused_sale_leaves_the_stock(call, product, own_sessions):
    assert call("POST", "/sales", _sale(product, 1, "1")).status_code == 422
    assert _stock(call) == 5


def test_sending_twice_sells_once(call, product):
    body = _sale(product, 1, "1250.50", request_id=str(uuid.uuid4()))
    first, second = call("POST", "/sales", body), call("POST", "/sales", body)
    assert first.json()["id"] == second.json()["id"] and _stock(call) == 4


def test_the_last_one_is_sold_once(product, headers, db_session, own_sessions):
    db_session.query(Product).update({"stock": 1})
    db_session.commit()

    buyer = TestClient(app)
    buy = lambda _: buyer.post("/dashboard/sales", json=_sale(product, 1, "1250.50"), headers=headers).status_code
    with ThreadPoolExecutor(6) as pool:
        assert sorted(pool.map(buy, range(6))) == [201] + [409] * 5
    db_session.expire_all()
    assert (db_session.query(Product).one().stock, db_session.query(Sale).count()) == (0, 1)


def test_refund_can_put_products_back(call, product):
    sale = call("POST", "/sales", _sale(product, 2, "2501")).json()
    refund = lambda amount, **more: call(
        "POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Returned", **more}
    ).status_code
    assert refund("1", restock=True) == 409
    assert (refund("1"), _stock(call)) == (201, 3)
    assert (refund("2500", restock=True), _stock(call)) == (201, 5)


def test_stock_is_changed_with_a_reason_and_never_below_nothing(call, product, db_session):
    path = f"/products/{product['id']}/stock"
    assert call("POST", path, {"change": 10, "reason": "Delivery"}).json()["stock"] == 15
    assert call("POST", path, {"change": -16, "reason": "Broken"}).status_code == 409
    assert call("POST", path, {"change": 1, "reason": ""}).status_code == 422
    entry = db_session.query(AuditEntry).filter_by(action="product.stock").one()
    assert entry.changes == {"stock": ["5", "15"], "reason": ["", "Delivery"]}


def test_archived_products_are_not_sold(call, product):
    assert call("PUT", f"/products/{product['id']}/archived", {"archived": True}).json()["low"] is False
    assert call("POST", "/sales", _sale(product, 1, "1250.50")).status_code == 404


def test_receipts_keep_the_old_name_and_price(call, product):
    sale = call("POST", "/sales", _sale(product, 1, "1250.50")).json()
    changed = call("PATCH", f"/products/{product['id']}", {"name": "New", "price": "2", "low_stock_at": 0}).json()
    assert (changed["name"], changed["price"], changed["stock"]) == ("New", 2, 4)
    line = call("GET", "/sales").json()["sales"][0]["lines"][0]
    assert (line["name"], line["amount"], sale["number"]) == ("Shampoo", 1250.5, 1)


@pytest.mark.parametrize("bad", [{"products": []}, {"quantity": 0}, {"twice": True}])
def test_bad_sales(call, product, bad):
    body = _sale(product, bad.get("quantity", 1), "1250.50")
    body["products"] = bad.get("products", body["products"] * (2 if bad.get("twice") else 1))
    assert call("POST", "/sales", body).status_code == 422


def test_other_salons_cannot_use_them(client, db_session, product):
    other = {"Authorization": f"Bearer {owner_token(_salon(db_session, 'two'))}"}
    assert client.get("/dashboard/products", headers=other).json() == []
    path = f"/dashboard/products/{product['id']}"
    assert client.patch(path, json={"name": "x", "price": "1"}, headers=other).status_code == 404
    assert client.post(f"{path}/stock", json={"change": 1, "reason": "x"}, headers=other).status_code == 404
    assert client.put(f"{path}/archived", json={"archived": True}, headers=other).status_code == 404
    assert client.post("/dashboard/sales", json=_sale(product, 1, "1250.50"), headers=other).status_code == 404
