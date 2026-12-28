"""CBZ-005: owners set opening hours and clients see them."""

import pytest

from app.auth.security import create_access_token
from app.models import Salon

WEEK = [
    {"day_of_week": 0, "start_time": "09:00", "end_time": "18:00"},
    {"day_of_week": 5, "start_time": "10:00", "end_time": "14:30"},
]


def _salon(db_session, slug):
    salon = Salon(slug=slug, name="Salon", category="unisex", address="Addr", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    token = create_access_token({"sub": "admin-1", "role": "salon_admin", "salon_id": str(salon.id)})
    return {"Authorization": f"Bearer {token}"}


def test_saving_replaces_the_week_and_shows_it_to_clients(client, db_session):
    headers = _salon(db_session, "salon-1")
    client.put("/dashboard/hours", json={"days": [{"day_of_week": 6, "start_time": "09:00", "end_time": "12:00"}]}, headers=headers)

    response = client.put("/dashboard/hours", json={"days": WEEK}, headers=headers)

    assert response.status_code == 200
    assert client.get("/dashboard/hours", headers=headers).json() == WEEK
    assert client.get("/salons/salon-1").json()["opening_hours"] == WEEK


def test_salons_do_not_share_hours(client, db_session):
    a, b = _salon(db_session, "salon-a"), _salon(db_session, "salon-b")
    client.put("/dashboard/hours", json={"days": WEEK}, headers=a)

    client.put("/dashboard/hours", json={"days": []}, headers=b)

    assert client.get("/dashboard/hours", headers=a).json() == WEEK
    assert client.get("/dashboard/hours", headers=b).json() == []


def test_sign_in_is_required(client):
    assert client.put("/dashboard/hours", json={"days": []}).status_code == 401


@pytest.mark.parametrize(
    "days",
    [
        [{"day_of_week": 7, "start_time": "09:00", "end_time": "18:00"}],
        [{"day_of_week": 0, "start_time": "18:00", "end_time": "09:00"}],
        [{"day_of_week": 0, "start_time": "09:00", "end_time": "09:00"}],
        [{"day_of_week": 0, "start_time": "9am", "end_time": "18:00"}],
        [{"day_of_week": 0, "start_time": "09:00", "end_time": "25:00"}],
        [WEEK[0], WEEK[0]],
    ],
)
def test_impossible_hours_are_refused(client, db_session, days):
    headers = _salon(db_session, "salon-1")

    assert client.put("/dashboard/hours", json={"days": days}, headers=headers).status_code == 422
