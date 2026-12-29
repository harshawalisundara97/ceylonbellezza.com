"""CBZ-059: promotions and packages have dates and limits, and the server keeps to them."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import localtime
from app.models import AuditEntry, Booking, ClientPackage, Sale, Salon, Service, Staff
from app.main import app
from tests.conftest import member_token, owner_token

TODAY = localtime.today()
day = lambda n: str(TODAY + timedelta(days=n))


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    other = Salon(slug="two", name="Two", category="unisex", address="1 Main St", city="Colombo")
    db_session.add_all([salon, other])
    db_session.flush()
    db_session.add_all(
        Service(salon_id=s.id, name=name, category="hair", price=1000, duration_minutes=30) for s in (salon, other) for name in ("Cut", "Colour")
    )
    db_session.add(Staff(salon_id=salon.id, name="Amal", bio="", commission_percent=10))
    db_session.commit()
    return salon


@pytest.fixture()
def headers(salon):
    return {"Authorization": f"Bearer {owner_token(salon)}"}


@pytest.fixture()
def call(client, headers):
    return lambda method, path, body=None: client.request(method, f"/dashboard{path}", json=body, headers=headers)


@pytest.fixture()
def service(db_session, salon):
    return lambda name="Cut", of=None: db_session.query(Service).filter_by(salon_id=(of or salon).id, name=name).one().id


@pytest.fixture()
def visit(db_session, salon, service):
    def _visit(email="jane@example.com", name="Cut", days=0, price=1000):
        start = localtime.day_start(TODAY + timedelta(days=days)) + timedelta(hours=10, minutes=db_session.query(Booking).count())
        booking = Booking(
            salon_id=salon.id, service_id=service(name), staff_id=db_session.query(Staff).one().id, customer_name="Jane Perera",
            customer_phone="0771234567", customer_email=email, gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30),
            price=price, status="confirmed",
        )
        db_session.add(booking)
        db_session.commit()
        return str(booking.id)

    return _visit


@pytest.fixture()
def pay(call):
    def _pay(booking, amount=0, **body):
        payments = [{"method": "cash", "amount": amount}] if amount else []
        return call("POST", "/sales", {"booking_id": booking, "payments": payments, **body})

    return _pay


@pytest.fixture()
def promote(call):
    def _promote(**terms):
        body = {"name": "New Year", "percent": 20, "first_day": day(0), "last_day": day(7), **terms}
        made = call("POST", "/promotions", body)
        assert made.status_code == 201, made.text
        return made.json()[0]["id"]

    return _promote


@pytest.fixture()
def sell(call, service, visit):
    """Sells a package of two haircuts to Jane."""

    def _sell(**terms):
        visit(days=-1)
        package = call("POST", "/packages", {"name": "Two cuts", "service_id": str(service()), "visits": 2, "price": "1500", "valid_days": 30, **terms}).json()[0]
        jane = call("GET", "/clients").json()["clients"][0]["id"]
        body = {"request_id": str(uuid.uuid4()), "package_id": package["id"], "method": "card"}
        sale = call("POST", f"/clients/{jane}/packages", body)
        assert sale.status_code == 201, sale.text
        assert call("POST", f"/clients/{jane}/packages", body).json()["id"] == sale.json()["id"]  # pressed twice
        return jane, sale.json(), call("GET", f"/clients/{jane}/packages").json()[0]["id"]

    return _sell


def test_a_promotion_takes_its_part_off_the_service_only(call, pay, promote, visit, db_session):
    promotion, booking = promote(), visit()
    assert call("GET", f"/sales/offers/{booking}").json()["promotions"] == [{"id": promotion, "name": "New Year", "discount": 200}]
    extras = [{"name": "Long hair", "price": "300"}]
    assert pay(booking, 1040, extras=extras, promotion_id=promotion).status_code == 422
    sale = pay(booking, 1100, extras=extras, promotion_id=promotion).json()
    assert (sale["discount"], sale["discount_reason"], sale["total"]) == (200, "New Year", 1100)
    assert [float(item.commission) for item in db_session.query(Sale).one().lines] == [80, 30]
    assert call("GET", "/promotions").json()[0]["used"] == 1


def test_an_amount_is_never_more_than_the_price(pay, promote, visit):
    assert pay(visit(price=300), promotion_id=promote(percent=None, amount="500")).json()["total"] == 0


@pytest.mark.parametrize(("first", "last", "visit_day", "status"), [
    (0, 0, 0, 201), (-7, -1, -1, 201), (-7, -1, 0, 409), (1, 7, 0, 409), (1, 7, 7, 201), (1, 7, 8, 409),
])
def test_the_day_of_the_visit_decides(pay, promote, visit, first, last, visit_day, status):
    assert pay(visit(days=visit_day), 800, promotion_id=promote(first_day=day(first), last_day=day(last))).status_code == status


def test_a_promotion_stops_at_its_limit(call, pay, promote, visit):
    promotion = promote(use_limit=1)
    first, second = visit("a@example.com"), visit("b@example.com")
    sale = pay(first, 800, promotion_id=promotion).json()
    refused = pay(second, 800, promotion_id=promotion)
    assert refused.status_code == 409 and "limit" in refused.json()["detail"]
    assert call("GET", "/promotions").json()[0]["state"] == "used_up"
    assert call("GET", f"/sales/offers/{second}").json()["promotions"] == []
    # A part given back still used it. All of it given back doesn't.
    refund = lambda amount: call("POST", f"/sales/{sale['id']}/refunds", {"method": "cash", "amount": amount, "reason": "Mistake"}).status_code
    assert refund("300") == 201 and pay(second, 800, promotion_id=promotion).status_code == 409
    assert refund("500") == 201 and pay(second, 800, promotion_id=promotion).status_code == 201


def test_the_last_use_is_given_once(headers, promote, visit, db_session, own_sessions):
    promotion = promote(use_limit=1)
    bookings = [visit(f"c{n}@example.com") for n in range(6)]
    buyer = TestClient(app)
    buy = lambda booking: buyer.post("/dashboard/sales", headers=headers, json={
        "booking_id": booking, "promotion_id": promotion, "payments": [{"method": "cash", "amount": 800}],
    }).status_code
    with ThreadPoolExecutor(6) as pool:
        assert sorted(pool.map(buy, bookings)) == [201] + [409] * 5


def test_once_for_each_client(pay, promote, visit):
    promotion = promote(once_per_client=True)
    assert pay(visit(), 800, promotion_id=promotion).status_code == 201
    assert pay(visit(), 800, promotion_id=promotion).status_code == 409
    assert pay(visit("ruwan@example.com"), 800, promotion_id=promotion).status_code == 201


def test_only_for_its_service_and_until_it_is_ended(call, pay, promote, visit, service):
    promotion = promote(service_id=str(service("Colour")))
    assert pay(visit(), 800, promotion_id=promotion).status_code == 409
    assert call("PUT", f"/promotions/{promotion}/archived", {"archived": True}).json()[0]["state"] == "ended"
    assert pay(visit(name="Colour"), 800, promotion_id=promotion).status_code == 409


@pytest.mark.parametrize("terms", [
    {"percent": None}, {"amount": "100"}, {"percent": 0}, {"percent": 101}, {"last_day": day(-1)}, {"use_limit": 0}, {"name": " "},
])
def test_promotions_that_make_no_sense(call, terms):
    assert call("POST", "/promotions", {"name": "X", "percent": 20, "first_day": day(0), "last_day": day(7), **terms}).status_code == 422


def test_a_package_pays_for_its_visits_and_no_more(call, pay, sell, visit):
    jane, sale, package = sell()
    assert (sale["total"], sale["lines"][0]["kind"], sale["customer_name"]) == (1500, "package", "Jane Perera")
    first, second, third = visit(), visit(), visit()
    assert pay(first, used_package_id=package).json()["total"] == 0
    assert pay(first, used_package_id=package).status_code == 409  # this booking is paid
    offered = call("GET", f"/sales/offers/{second}").json()["packages"]
    assert [(p["id"], p["left"]) for p in offered] == [(package, 1)]
    paid = pay(second, 300, used_package_id=package, extras=[{"name": "Long hair", "price": "300"}]).json()
    assert (paid["discount"], paid["discount_reason"]) == (1000, "Two cuts")
    assert pay(third, used_package_id=package).status_code == 409
    assert call("GET", f"/clients/{jane}/packages").json()[0]["state"] == "used_up"
    assert call("GET", "/sales").json()["taken"] == 1800


def test_a_visit_recorded_by_mistake_can_be_undone(call, pay, sell, visit, db_session):
    jane, sold, package = sell()
    booking = visit()
    sale = pay(booking, used_package_id=package).json()
    undo = lambda sale: call("POST", f"/sales/{sale['id']}/cancel", {"reason": "Wrong client"})
    assert undo(sold).status_code == 409  # money was paid: refund it
    assert undo(sale).json()["cancelled"] is True and undo(sale).status_code == 409
    assert call("GET", f"/clients/{jane}/packages").json()[0]["left"] == 2
    assert pay(booking, 1000).status_code == 201
    assert db_session.query(AuditEntry).filter_by(action="sale.cancelled").one().changes == {"reason": ["", "Wrong client"]}


def test_a_package_has_a_last_day_a_service_and_an_owner(pay, sell, visit):
    _, _, package = sell(valid_days=5)
    assert pay(visit(days=6), used_package_id=package).status_code == 409
    assert pay(visit(name="Colour"), used_package_id=package).status_code == 409
    assert pay(visit("ruwan@example.com"), used_package_id=package).status_code == 409
    assert pay(visit(days=5), used_package_id=package).status_code == 201


def test_a_refunded_package_is_over(call, pay, sell, visit):
    jane, sale, package = sell()
    call("POST", f"/sales/{sale['id']}/refunds", {"method": "card", "amount": 1500, "reason": "Moved away"})
    assert call("GET", f"/clients/{jane}/packages").json()[0]["state"] == "refunded"
    assert pay(visit(), used_package_id=package).status_code == 409


def test_packages_follow_a_merge_and_leave_with_the_client(call, sell, visit, db_session):
    jane, _, package = sell()
    visit("jane.p@example.com", days=-2)
    other = next(c["id"] for c in call("GET", "/clients").json()["clients"] if c["id"] != jane)
    assert call("POST", f"/clients/{other}/merge", {"other_id": jane}).status_code == 200
    assert [p["id"] for p in call("GET", f"/clients/{other}/packages").json()] == [package]
    assert call("GET", f"/clients/{other}/export").json()["packages"][0]["name"] == "Two cuts"
    db_session.query(Booking).update({"status": "completed"})
    db_session.commit()
    assert call("DELETE", f"/clients/{other}").status_code == 204
    assert db_session.query(ClientPackage).count() == 0
    assert [s.customer_name for s in db_session.query(Sale)] == ["Deleted client"]


def test_one_offer_at_a_time(pay, promote, sell, visit):
    promotion, (_, _, package) = promote(), sell()
    assert pay(visit(), promotion_id=promotion, used_package_id=package).status_code == 422
    assert pay(visit(), promotion_id=promotion, discount_percent=10).status_code == 422


def test_other_salons_offers_are_out_of_reach(client, call, promote, sell, service, db_session):
    promotion, (jane, _, package) = promote(), sell()
    other = db_session.query(Salon).filter_by(slug="two").one()
    theirs = {"Authorization": f"Bearer {owner_token(other)}"}
    start = datetime.now(timezone.utc)
    booking = Booking(
        salon_id=other.id, service_id=service("Cut", other), customer_name="Jane", customer_phone="0771234567", customer_email="jane@example.com",
        gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status="confirmed",
    )
    db_session.add(booking)
    db_session.commit()
    for offer in ({"promotion_id": promotion}, {"used_package_id": package}):
        assert client.post("/dashboard/sales", headers=theirs, json={"booking_id": str(booking.id), "payments": [], **offer}).status_code == 404
    assert client.get(f"/dashboard/clients/{jane}/packages", headers=theirs).status_code == 404
    assert client.put(f"/dashboard/promotions/{promotion}/archived", headers=theirs, json={"archived": True}).status_code == 404
    assert call("GET", f"/sales/offers/{booking.id}").status_code == 404
    foreign = {"name": "X", "service_id": str(service("Cut", other)), "visits": 2, "price": "1", "valid_days": 1}
    assert call("POST", "/packages", foreign).status_code == 404


def test_stylists_sell_nothing(client, salon, db_session):
    stylist = {"Authorization": f"Bearer {member_token(salon, 'stylist', db_session.query(Staff).one().id)}"}
    assert client.get("/dashboard/promotions", headers=stylist).status_code == 403


def test_visitors_see_what_they_can_have_now(client, call, promote, sell):
    promote(name="Now", once_per_client=True)
    promote(name="Later", first_day=day(1))
    promote(name="Past", first_day=day(-3), last_day=day(-1))
    sell()
    shown = client.get("/salons/one").json()
    assert shown["promotions"] == [
        {"name": "Now", "percent": 20, "amount": None, "service_name": None, "last_day": day(7), "once_per_client": True}
    ]
    assert shown["packages"] == [{"name": "Two cuts", "service_name": "Cut", "visits": 2, "price": 1500, "valid_days": 30}]
    package = call("GET", "/packages").json()[0]["id"]
    call("PUT", f"/packages/{package}/archived", {"archived": True})
    assert client.get("/salons/one").json()["packages"] == []
