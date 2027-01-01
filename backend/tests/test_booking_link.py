"""CBZ-101: a salon's QR code, poster and short links, and how often they are opened."""

import base64
from datetime import timedelta

import pytest
import segno

from app import localtime
from app.config import settings
from app.models import LinkOpens, Salon
from tests.conftest import member_token


@pytest.fixture(autouse=True)
def site(monkeypatch):
    monkeypatch.setattr(settings, "frontend_url", "https://salons.example/")


@pytest.fixture()
def salon(db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return salon


@pytest.fixture()
def kit(client, salon):
    def _kit(role="owner", status=200):
        answer = client.get("/dashboard/booking-link", headers={"Authorization": f"Bearer {member_token(salon, role)}"})
        assert answer.status_code == status
        return answer.json()

    return _kit


def opened(client, source, slug="one"):
    return client.post(f"/salons/{slug}/opens", json={"source": source}).status_code


def test_each_place_has_its_own_short_link(kit):
    links = {link["source"]: link["address"] for link in kit()["links"]}

    assert links == {
        "poster": "https://salons.example/b/one/poster",
        "facebook": "https://salons.example/b/one/facebook",
        "instagram": "https://salons.example/b/one/instagram",
        "whatsapp": "https://salons.example/b/one/whatsapp",
    }


def test_the_code_holds_the_posters_address(kit):
    code = segno.make("https://salons.example/b/one/poster", error="m", micro=False)
    answer = kit()

    assert answer["code_svg"] == code.svg_data_uri(scale=10, border=4, light="#fff")
    picture = answer["code_png"]
    assert picture.startswith("data:image/png;base64,") and base64.b64decode(picture.split(",")[1]).startswith(b"\x89PNG")


def test_openings_are_counted_by_source(client, kit):
    assert [opened(client, source) for source in ("poster", "poster", "instagram")] == [204] * 3

    assert {link["source"]: link["opened"] for link in kit()["links"]} == {"poster": 2, "facebook": 0, "instagram": 1, "whatsapp": 0}


def test_only_the_last_thirty_days_are_shown(db_session, salon, kit):
    today = localtime.today()
    db_session.add_all(LinkOpens(salon_id=salon.id, source="poster", day=today - timedelta(days=ago), count=5) for ago in (0, 29, 30))
    db_session.commit()

    assert kit()["links"][0]["opened"] == 10


def test_nothing_about_the_visitor_is_kept(client, db_session):
    columns = {column.name for column in LinkOpens.__table__.columns}
    assert columns == {"salon_id", "source", "day", "count"}


def test_unknown_sources_and_salons_are_not_counted(client, db_session, salon):
    assert opened(client, "elsewhere") == 422
    assert opened(client, "poster", "nobody") == 404
    salon.status = "suspended"
    db_session.commit()
    assert opened(client, "poster") == 404
    assert db_session.query(LinkOpens).count() == 0


def test_one_address_cannot_run_up_the_count(client, db_session, salon):
    answers = [opened(client, "poster") for _ in range(31)]

    assert answers == [204] * 30 + [429]
    assert db_session.query(LinkOpens).one().count == 30


def test_a_salon_sees_only_its_own(client, db_session, salon, kit):
    db_session.add(Salon(slug="two", name="Two", category="unisex", address="x", city="Galle"))
    db_session.commit()
    opened(client, "poster", "two")

    assert kit()["links"][0]["opened"] == 0


def test_who_can_see_it(client, kit):
    kit("manager")
    kit("stylist", 403)
    assert client.get("/dashboard/booking-link").status_code == 401


def test_it_says_when_the_link_does_not_lead_to_booking_yet(db_session, salon, kit):
    assert kit()["works"] is True
    salon.enabled_modules = {"booking": False}
    db_session.commit()
    assert kit()["works"] is False
