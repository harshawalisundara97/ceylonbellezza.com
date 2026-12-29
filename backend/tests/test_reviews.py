"""CBZ-049: reviews come only from completed visits, once each."""

from datetime import datetime, timedelta, timezone

import pytest

from app.booking_link import token_for
from app.models import AuditEntry, Booking, Review, Salon, Service
from tests.conftest import owner_token, platform_token


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.flush()
    db_session.add(Service(salon_id=salon.id, name="Cut", description="", category="hair", price=1000, duration_minutes=30))
    db_session.commit()
    return salon


@pytest.fixture()
def visit(db_session, salon):
    def _visit(status="completed", hours_ago=2, name="Jane Perera"):
        start = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
        booking = Booking(
            salon_id=salon.id, service_id=db_session.query(Service).one().id, customer_name=name, customer_phone="0771234567",
            customer_email="jane@example.com", gender="female", scheduled_at=start, ends_at=start + timedelta(minutes=30), price=1000, status=status,
        )
        db_session.add(booking)
        db_session.commit()
        return booking

    return _visit


@pytest.fixture()
def write(client):
    return lambda booking, **body: client.post(
        "/booking/review", json={"rating": 5, "comment": "Lovely", **body}, headers={"X-Booking-Token": token_for(booking.id)}
    )


@pytest.fixture()
def operator(client):
    return lambda method, path, body=None: client.request(method, path, json=body, headers={"Authorization": f"Bearer {platform_token()}"})


def test_review_of_a_completed_visit_is_public(client, visit, write):
    written = write(visit(), rating=4, comment=" Very kind. ")
    assert written.status_code == 201
    assert written.json()["review"] == {"rating": 4, "comment": "Very kind."} and written.json()["can_review"] is False
    write(visit(name="Amal"), rating=5, comment="")

    found = client.get("/salons/one/reviews").json()
    assert found["total"] == 2
    assert [(r["author"], r["rating"], r["service_name"]) for r in found["reviews"]] == [("Amal", 5, "Cut"), ("Jane", 4, "Cut")]
    assert "Perera" not in str(found) and "jane@" not in str(found)
    page = client.get("/salons/one").json()
    assert (page["rating"], page["review_count"]) == (4.5, 2)
    listed = client.get("/search").json()["salons"][0]
    assert (listed["rating"], listed["review_count"]) == (4.5, 2)


def test_only_once(visit, write, db_session):
    booking = visit()
    assert [write(booking).status_code, write(booking, rating=1).status_code] == [201, 409]
    assert db_session.query(Review).one().rating == 5


@pytest.mark.parametrize("status", ["pending", "confirmed", "cancelled", "no_show"])
def test_other_bookings_cannot_be_reviewed(client, visit, write, status):
    booking = visit(status)
    assert write(booking).status_code == 409
    assert client.get("/booking", headers={"X-Booking-Token": token_for(booking.id)}).json()["can_review"] is False


def test_needs_the_private_link(client, visit):
    visit()
    assert client.post("/booking/review", json={"rating": 5}, headers={"X-Booking-Token": "made-up"}).status_code == 404


@pytest.mark.parametrize("bad", [{"rating": 0}, {"rating": 6}, {"rating": None}, {"comment": "x" * 1001}])
def test_bad_review(visit, write, bad):
    assert write(visit(), **bad).status_code == 422


def test_salon_cannot_remove_a_bad_review(client, salon, visit, write):
    booking = visit()
    write(booking, rating=1)
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    assert client.patch(f"/dashboard/bookings/{booking.id}", json={"status": "no_show"}, headers=headers).status_code == 200

    found = client.get("/salons/one/reviews").json()
    assert found["total"] == 1
    assert client.patch(f"/admin/reviews/{found['reviews'][0]['id']}", json={"hidden": True}, headers=headers).status_code == 401


def test_operator_hides_and_shows(client, visit, write, operator, db_session):
    write(visit())
    review = operator("GET", "/admin/reviews").json()[0]
    assert review["salon_name"] == "One" and review["hidden"] is False
    path = f"/admin/reviews/{review['id']}"

    assert operator("PATCH", path, {"hidden": True}).json()["hidden"] is True
    assert client.get("/salons/one/reviews").json() == {"reviews": [], "total": 0}
    assert client.get("/salons/one").json()["rating"] is None
    operator("PATCH", path, {"hidden": False})
    assert client.get("/salons/one/reviews").json()["total"] == 1
    assert [e.action for e in db_session.query(AuditEntry).order_by(AuditEntry.id)] == ["review.hidden", "review.shown"]
    assert client.get("/admin/reviews").status_code == 401


def test_suspended_salon_shows_none(client, salon, visit, write, db_session):
    write(visit())
    salon.status = "suspended"
    db_session.commit()
    assert client.get("/salons/one/reviews").json()["total"] == 0


def test_paging(client, visit, write):
    for number in range(7):
        write(visit(name=f"Client{number}"))
    pages = [client.get("/salons/one/reviews", params={"skip": skip}).json()["reviews"] for skip in (0, 5)]
    assert [len(p) for p in pages] == [5, 2] and len({r["id"] for p in pages for r in p}) == 7


def test_best_rated_first(client, db_session, visit, write):
    write(visit(), rating=2)
    db_session.add(Salon(slug="two", name="A New One", category="unisex", address="2 Main St", city="Kandy"))
    db_session.commit()
    assert [s["name"] for s in client.get("/search", params={"sort": "rating"}).json()["salons"]] == ["One", "A New One"]


def test_client_is_asked_after_a_recent_visit(client, salon, visit, outbox):
    headers = {"Authorization": f"Bearer {owner_token(salon)}"}
    complete = lambda booking: client.patch(f"/dashboard/bookings/{booking.id}", json={"status": "completed"}, headers=headers)
    complete(visit("confirmed", hours_ago=24 * 30))
    assert len(outbox) == 0
    complete(visit("confirmed"))
    assert len(outbox) == 1 and "How was your visit" in str(outbox)
