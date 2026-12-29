"""CBZ-027 and CBZ-030: safe headers, and errors that can be found without exposing anyone."""

import json
import logging

import pytest

from app import observability
from app.config import settings
from app.models import SalonLead

LEAD = {"contact_name": "Nimal Secret", "contact_phone": "0771234567", "contact_email": "nimal@example.com"}
ORIGIN = {"Origin": settings.frontend_url}


@pytest.fixture(autouse=True)
def fresh_alerts():
    observability._last_alert.clear()


@pytest.fixture()
def broken(db_session, monkeypatch):
    """Saving a partner request fails with a real database error, which repeats the values."""
    monkeypatch.setattr("app.routers.leads.SalonLead", lambda **values: SalonLead(**{**values, "contact_name": "Nimal Secret" * 50}))


def _lines(caplog):
    return [json.loads(observability.JsonFormatter().format(record)) for record in caplog.records if record.name.startswith("app")]


def test_headers_on_every_answer(client):
    for path in ("/health", "/salons/unknown", "/no-such-address"):
        headers = client.get(path).headers
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["Content-Security-Policy"].startswith("default-src 'none'")
        assert headers["Referrer-Policy"] == "no-referrer"
        assert headers["Cache-Control"] == "no-store"
    assert client.get("/health").headers["X-Request-ID"] != client.get("/health").headers["X-Request-ID"]


def test_error_is_logged_with_its_id_and_nothing_personal(client, broken, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        response = client.post("/leads", json=LEAD, headers=ORIGIN)

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == settings.frontend_url  # or the site could not read it
    error = next(line for line in _lines(caplog) if line["message"] == "unhandled error")
    assert error["route"] == "POST /leads"
    assert error["error"].startswith("DataError") and any("leads.py" in place for place in error["where"])
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    everything = json.dumps(_lines(caplog)) + caplog.text + response.text
    assert "Nimal" not in everything and "0771234567" not in everything and "nimal@" not in everything


def test_request_log_uses_the_route_not_the_address(client, db_session, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        client.get("/salons/some-private-looking-slug")
        client.delete("/dashboard/services/some-private-looking-id")

    seen = [(line["route"], line["status"]) for line in _lines(caplog) if line["message"] == "request"]
    assert seen == [("GET /salons/{slug}", 404), ("DELETE /dashboard/services/{service_id}", 401)]
    assert "private" not in caplog.text


def test_operator_is_told_once_an_hour(client, db_session, broken, outbox, monkeypatch):
    monkeypatch.setattr(settings, "alert_email", "team@example.com")
    response = client.post("/leads", json=LEAD)
    db_session.rollback()  # the tests share one session; real requests each have their own
    client.post("/leads", json=LEAD)

    assert len(outbox) == 1 and outbox[0]["to"] == "team@example.com"
    assert response.json()["request_id"] in outbox[0]["text"]
    assert "Nimal" not in outbox[0]["text"]


def test_no_alert_without_an_address(client, broken, outbox):
    client.post("/leads", json=LEAD)

    assert outbox == []


def test_request_id_reaches_log_lines_written_by_routes(client, db_session, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr("app.routers.leads.enforce", lambda *a: seen.append(observability.request_id.get()))
    response = client.post("/leads", json=LEAD)

    assert seen == [response.headers["X-Request-ID"]]
