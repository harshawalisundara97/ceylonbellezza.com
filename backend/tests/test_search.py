"""CBZ-046, 047, 048: finding salons by service, distance and free day."""

from datetime import datetime, timedelta, timezone

import pytest

from app.localtime import today
from app.models import Booking, Salon, Service, Staff, TimeOff
from tests.conftest import open_every_day

DAY = today() + timedelta(days=2)
# Kandy, Colombo and Galle
PLACES = {"kandy": (7.2906, 80.6337), "colombo": (6.9271, 79.8612), "galle": (6.0535, 80.2210)}


@pytest.fixture()
def add(db_session):
    def _add(name, services=(("Haircut", 1000),), city="Colombo", place=None, hours=False, **more):
        latitude, longitude = PLACES[place] if place else (None, None)
        salon = Salon(
            slug=name.lower().replace(" ", "-"), name=name, address="1 Main St", city=city,
            latitude=latitude, longitude=longitude, **{"category": "unisex", **more},
        )
        db_session.add(salon)
        db_session.flush()
        for service, price in services:
            db_session.add(Service(salon_id=salon.id, name=service, description="", category="hair", price=price, duration_minutes=60))
        db_session.commit()
        if hours:
            open_every_day(db_session, salon, "09:00", "10:00")  # room for one appointment
        return salon

    return _add


@pytest.fixture()
def search(client):
    return lambda **params: client.get("/search", params=params)


@pytest.fixture()
def names(search):
    return lambda **params: [s["name"] for s in search(**params).json()["salons"]]


def test_by_service(add, names, search):
    add("Alpha", [("Women's Haircut", 2500), ("Facial", 4000)])
    add("Beta", [("Hair Cut", 800)])
    add("Gamma", [("Manicure", 1500)])

    assert names(q="haircut") == ["Alpha", "Beta"]
    assert names(q="HAIR cut") == ["Alpha", "Beta"]
    assert names(q="facial") == ["Alpha"]
    assert names(q="massage") == []
    assert search(q="facial").json()["salons"][0]["matching_services"] == [{"name": "Facial", "price": 4000, "has_options": False}]


def test_by_name_city_and_service_together(add, names, search):
    add("Glow Studio", [("Facial", 3000)], city="Kandy")
    add("Glow Bar", [("Manicure", 1500)], city="Kandy")

    assert names(q="glow") == ["Glow Bar", "Glow Studio"]
    assert names(q="kandy facial") == ["Glow Studio"]
    assert names(q="glow facial") == ["Glow Studio"]
    assert search(q="glow").json()["salons"][0]["matching_services"] == []


def test_archived_services_and_suspended_salons_are_not_found(add, names, db_session):
    add("Hidden", status="suspended")
    salon = add("Alpha")
    db_session.query(Service).filter_by(salon_id=salon.id).one().archived = True
    db_session.commit()

    assert names(q="haircut") == [] and names() == ["Alpha"]


@pytest.mark.parametrize("q", ["%", "_", "\\", "' OR 1=1 --", "\x00"])
def test_special_characters_are_ordinary_text(add, search, q):
    add("Alpha")
    response = search(q=q)
    assert response.status_code == 200
    assert response.json()["total"] == (1 if q == "\x00" else 0)


def test_filters_and_choices(add, names, search):
    add("Alpha", [("Haircut", 1000)], city="Kandy", category="mens")
    add("Beta", [("Haircut", 3000), ("Colour", 9000)], city="Galle")
    add("Empty", [], city="Galle")

    assert names(city="galle") == ["Beta", "Empty"] and names(category="mens") == ["Alpha"]
    assert names(min_price=2000) == ["Beta"] and names(max_price=2000) == ["Alpha"]
    assert names(sort="price-asc") == ["Alpha", "Beta", "Empty"] and names(sort="price-desc") == ["Beta", "Alpha", "Empty"]
    body = search(city="Kandy").json()
    assert body["cities"] == [{"name": "Galle", "count": 2}, {"name": "Kandy", "count": 1}]
    assert (body["lowest_price"], body["highest_price"]) == (1000, 3000)


def test_paging_shows_every_salon_once(add, search):
    for number in range(7):
        add(f"Same Name {number}")
    pages = [search(per_page=3, page=n, sort="price-asc").json() for n in (1, 2, 3, 4)]

    assert [len(p["salons"]) for p in pages] == [3, 3, 1, 0]
    assert {(p["total"], p["pages"]) for p in pages} == {(7, 3)}
    assert len({s["slug"] for p in pages for s in p["salons"]}) == 7
    assert search(q="nothing").json()["pages"] == 1


def test_nearest_first(add, search):
    add("Far", place="galle")
    add("Near", place="kandy")
    add("Middle", place="colombo")
    add("Unknown")
    latitude, longitude = PLACES["kandy"]
    found = search(latitude=latitude, longitude=longitude, sort="distance").json()["salons"]

    assert [s["name"] for s in found] == ["Near", "Middle", "Far", "Unknown"]
    assert found[0]["distance_km"] == 0 and found[3]["distance_km"] is None
    assert 92 < found[1]["distance_km"] < 97  # Kandy to Colombo in a straight line


def test_distance_needs_a_place(search):
    assert search(sort="distance").status_code == 422
    assert search(latitude=91, longitude=0).status_code == 422


def test_free_day(add, names, db_session):
    full, off = add("Full", hours=True), add("Off", hours=True)
    add("Free", hours=True)
    add("No Hours")
    add("Not Online", hours=True, enabled_modules={"booking": False})
    service = db_session.query(Service).filter_by(salon_id=full.id).one()
    start = datetime(DAY.year, DAY.month, DAY.day, 3, 30, tzinfo=timezone.utc)  # 09:00
    db_session.add(Booking(
        salon_id=full.id, service_id=service.id, customer_name="A", customer_phone="0771234567", customer_email="", gender="female",
        scheduled_at=start, ends_at=start + timedelta(hours=1), price=1000, status="pending",
    ))
    db_session.add(TimeOff(salon_id=off.id, first_day=DAY, last_day=DAY))
    db_session.commit()

    assert names(free_on=DAY.isoformat()) == ["Free"]
    assert names(free_on=(DAY + timedelta(days=1)).isoformat()) == ["Free", "Full", "Off"]
    assert names(free_on=(today() - timedelta(days=1)).isoformat()) == [] and names(free_on=(DAY + timedelta(days=200)).isoformat()) == []


def test_free_day_looks_at_the_service_searched_for(add, names, db_session):
    """Someone is free that day, but nobody who does facials."""
    salon = add("Alpha", [("Haircut", 1000), ("Facial", 2000)], hours=True)
    haircut = db_session.query(Service).filter_by(name="Haircut").one()
    db_session.add(Staff(salon_id=salon.id, name="Amal", bio="", services=[haircut]))
    db_session.commit()

    day = DAY.isoformat()
    assert names(q="haircut", free_on=day) == ["Alpha"] and names(q="alpha", free_on=day) == ["Alpha"]
    assert names(q="facial", free_on=day) == [] and names(q="facial") == ["Alpha"]


def test_free_day_with_paging(add, search):
    for number in range(4):
        add(f"Salon {number}", hours=number != 1)
    body = search(free_on=DAY.isoformat(), per_page=2, page=2).json()
    assert (body["total"], body["pages"], [s["name"] for s in body["salons"]]) == (3, 2, ["Salon 3"])
