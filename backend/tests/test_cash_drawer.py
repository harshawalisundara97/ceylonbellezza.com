"""CBZ-128: the cash in the drawer is counted against what should be there, and a closed day never changes."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import CashDrawer, ClientRecord, Package, Salon, Service
from tests.conftest import owner_token


def _make(db_session, slug):
    salon = Salon(slug=slug, name=slug, category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add(Service(salon_id=salon.id, name="Cut", category="hair", price=1000, duration_minutes=30))
    db_session.commit()
    return salon


@pytest.fixture()
def salon(db_session):
    return _make(db_session, "one")


def caller(client, salon):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def call(client, salon):
    return caller(client, salon)


@pytest.fixture()
def sell(call, db_session, salon):
    service = str(db_session.query(Service).filter_by(salon_id=salon.id).one().id)

    def _sell(**paid):
        sale = call("POST", "/sales", {"services": [{"service_id": service}], "payments": [{"method": m, "amount": a} for m, a in paid.items()]})
        assert sale.status_code == 201, sale.text
        return sale.json()

    return _sell


def start(call, amount=5000):
    opened = call("POST", "/cash/open", {"opening": amount})
    assert opened.status_code == 201, opened.text
    return opened.json()


def close(call, drawer, counted, reason=""):
    return call("POST", "/cash/close", {"drawer_id": drawer["id"], "counted": counted, "reason": reason})


def refund(call, sale, amount, method="cash"):
    return call("POST", f"/sales/{sale['id']}/refunds", {"method": method, "amount": amount, "reason": "Unhappy"})


def test_what_should_be_in_the_drawer(call, sell):
    start(call)
    sell(cash=1000)
    sell(card=600, cash=400)
    assert refund(call, sell(card=1000), 250).status_code == 201
    assert call("POST", "/cash/moves", {"kind": "in", "amount": 2000, "reason": "Change from the bank"}).status_code == 201
    assert call("POST", "/cash/moves", {"kind": "out", "amount": 300, "reason": "Milk"}).status_code == 201

    drawer = call("GET", "/cash").json()["open"]
    assert (drawer["opening"], drawer["sales"], drawer["refunds"], drawer["money_in"], drawer["money_out"]) == (5000, 1400, 250, 2000, 300)
    assert drawer["expected"] == 7850 and drawer["counted"] is None
    assert [m["reason"] for m in drawer["moves"]] == ["Change from the bank", "Milk"]


def test_closing_records_the_difference_with_a_reason(call, sell):
    drawer = start(call)
    sell(cash=1000)

    refused = close(call, drawer, 5900)
    assert refused.status_code == 422 and "100.00" in refused.json()["detail"]
    closed = close(call, drawer, 5900, "Wrong change")
    assert closed.status_code == 200
    assert (closed.json()["expected"], closed.json()["counted"], closed.json()["difference"]) == (6000, 5900, -100)
    state = call("GET", "/cash").json()
    assert state["open"] is None and state["closed"][0]["reason"] == "Wrong change"


def test_no_reason_when_it_matches(call):
    assert close(call, start(call), 5000).json()["difference"] == 0


def test_closing_twice(call):
    drawer = start(call)
    close(call, drawer, 5000)

    assert close(call, drawer, 1, "x").status_code == 409
    start(call, 100)
    assert close(call, drawer, 1, "x").status_code == 409  # an old page can't close the new drawer
    assert call("GET", "/cash").json()["open"]["opening"] == 100


def test_a_closed_day_does_not_change(call, sell):
    drawer = start(call)
    sale = sell(cash=1000)
    before = close(call, drawer, 6000).json()

    sell(cash=1000)
    refund(call, sale, 1000)
    state = call("GET", "/cash").json()
    assert state["closed"] == [before]
    assert state["outside"] == 0  # 1,000 came in and 1,000 went out
    assert call("POST", "/cash/moves", {"kind": "in", "amount": 1, "reason": "x"}).status_code == 409

    start(call, 200)
    refund(call, sell(card=1000), 500)
    assert call("GET", "/cash").json()["open"]["expected"] == -300
    assert call("GET", "/cash").json()["closed"] == [before]


def test_cash_taken_while_closed_is_shown(call, sell):
    sell(cash=1000)
    assert call("GET", "/cash").json()["outside"] == 0  # this salon has never used the drawer

    close(call, start(call), 5000)
    sell(cash=1000)
    sell(card=1000)
    assert call("GET", "/cash").json()["outside"] == 1000
    start(call, 6000)
    assert call("GET", "/cash").json()["outside"] == 0


def test_a_package_paid_in_cash_counts(call, db_session, salon):
    service = db_session.query(Service).filter_by(salon_id=salon.id).one()
    package = Package(salon_id=salon.id, name="Five", service_id=service.id, visits=5, price=4000, valid_days=90)
    record = ClientRecord(salon_id=salon.id, name="Jane", phone="0771234567", email="")
    db_session.add_all([package, record])
    db_session.commit()
    start(call)
    assert call("POST", f"/clients/{record.id}/packages", {"package_id": str(package.id), "method": "cash", "request_id": str(uuid.uuid4())}).status_code == 201

    assert call("GET", "/cash").json()["open"]["expected"] == 9000


def test_only_one_open_drawer(call, db_session, salon):
    start(call)
    assert call("POST", "/cash/open", {"opening": 1}).status_code == 409
    db_session.add(CashDrawer(salon_id=salon.id, opening=1))
    with pytest.raises(IntegrityError):
        db_session.commit()


@pytest.mark.parametrize("path, body", [
    ("open", {"opening": -1}), ("moves", {"kind": "out", "amount": 10, "reason": " "}), ("moves", {"kind": "in", "amount": 0, "reason": "x"}),
    ("moves", {"kind": "gift", "amount": 1, "reason": "x"}),
])
def test_bad_input(call, path, body):
    if path != "open":
        start(call)
    assert call("POST", f"/cash/{path}", body).status_code == 422


def test_more_than_is_there_cannot_be_taken_out(call):
    start(call, 100)
    assert call("POST", "/cash/moves", {"kind": "out", "amount": 101, "reason": "x"}).status_code == 409


def test_salons_are_apart(client, call, sell, db_session):
    other = caller(client, _make(db_session, "two"))
    drawer = start(call)
    theirs = start(other, 1)
    sell(cash=1000)

    assert other("GET", "/cash").json()["open"]["expected"] == 1
    assert close(other, drawer, 0, "x").status_code == 409
    assert call("GET", "/cash").json()["open"]["expected"] == 6000
    assert theirs["id"] != drawer["id"]
