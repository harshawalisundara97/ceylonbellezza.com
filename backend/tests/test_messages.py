"""CBZ-073: emails are saved with the change they are about, sent after the answer, and tried again if that fails."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app import messages
from app.config import settings
from app.main import app
from app.models import Message, Salon, SalonAdmin
from tests.conftest import member_token

SECRET = {"Authorization": "Bearer a-secret-for-the-tests"}


@pytest.fixture()
def resend(monkeypatch):
    """Stands in for the email service. Set `status` to what it answers, or to an exception."""

    class Resend:
        status, calls = 200, []

        def post(self, url, *, headers, json, timeout):
            self.calls.append((headers["Idempotency-Key"], json))
            if isinstance(self.status, Exception):
                raise self.status
            return httpx.Response(self.status, json={})

    service = Resend()
    service.calls = []
    monkeypatch.setattr("app.email.httpx.post", service.post)
    return service


@pytest.fixture()
def clock(monkeypatch):
    now = {"now": datetime.now(timezone.utc)}
    monkeypatch.setattr(messages, "_now", lambda: now["now"])
    return now


@pytest.fixture()
def queue(db_session):
    def _queue(to="jane@example.com", **more):
        assert messages.queue(db_session, "test", to, "Hello", ["A secret link"], **more)
        db_session.commit()

    return _queue


def _only(db_session) -> Message:
    db_session.expire_all()
    return db_session.query(Message).one()


def test_sent_once_and_its_content_deleted(queue, resend, db_session):
    queue()
    assert messages.send_due() == 1 and messages.send_due() == 0

    message = _only(db_session)
    assert (message.status, message.attempts, message.content) == ("sent", 1, None)
    assert resend.calls[0][1]["to"] == "jane@example.com"


def test_failures_are_tried_again_later_and_later(queue, resend, clock, db_session):
    queue()
    resend.status = httpx.ConnectTimeout("jane@example.com")
    waits = []
    for _ in range(4):
        before = clock["now"]
        messages.send_due()
        clock["now"] = _only(db_session).next_try_at
        waits.append(clock["now"] - before)
    assert waits == sorted(waits) and waits[0] >= timedelta(minutes=1) and waits[-1] > 10 * waits[0]

    resend.status = 200
    assert messages.send_due() == 1
    assert _only(db_session).status == "sent"
    assert len({key for key, _ in resend.calls}) == 1  # so the service can tell it is the same email


def test_not_tried_before_its_time(queue, resend, db_session):
    queue()
    resend.status = 500
    messages.send_due()
    messages.send_due()

    assert len(resend.calls) == 1


def test_gives_up_in_the_end(queue, resend, clock, db_session, caplog):
    queue()
    resend.status = 500
    for _ in range(20):
        messages.send_due()
        clock["now"] += timedelta(hours=12)

    message = _only(db_session)
    assert (message.status, message.content) == ("failed", None)
    assert len(resend.calls) < 10 and "message given up: kind=test" in caplog.text


def test_not_sent_once_it_is_useless(queue, resend, clock, db_session):
    queue(useful_for=timedelta(hours=1))
    clock["now"] += timedelta(hours=2)

    assert messages.send_due() == 0
    assert resend.calls == [] and _only(db_session).status == "failed"


def test_several_workers_send_each_once(queue, resend):
    for n in range(12):
        queue(f"c{n}@example.com")
    with ThreadPoolExecutor(4) as pool:
        sent = sum(pool.map(lambda _: messages.send_due(), range(4)))

    assert sent == 12
    assert sorted(call["to"] for _, call in resend.calls) == sorted(f"c{n}@example.com" for n in range(12))


def test_a_crash_after_sending_repeats_the_same_request(queue, resend, clock, db_session, monkeypatch):
    queue()
    finish = messages._finish
    monkeypatch.setattr(messages, "_finish", lambda *args: (_ for _ in ()).throw(KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):
        messages.send_due()
    monkeypatch.setattr(messages, "_finish", finish)
    assert messages.send_due() == 0  # someone may still be busy with it

    clock["now"] += timedelta(minutes=10)
    assert messages.send_due() == 1
    assert resend.calls[0] == resend.calls[1]  # the service answers a repeated key without sending again


def test_a_change_that_is_not_saved_sends_nothing(resend, db_session):
    messages.queue(db_session, "test", "jane@example.com", "Hello", ["Text"])
    db_session.rollback()

    assert messages.send_due() == 0


def test_nothing_readable_is_stored_or_logged(queue, resend, db_session, caplog):
    resend.status = 500
    queue(details={"Link": "https://example.lk/#token"})
    messages.send_due()

    stored = json.dumps({c.name: str(getattr(_only(db_session), c.name)) for c in Message.__table__.columns})
    for private in ("jane", "secret", "token"):
        assert private not in stored and private not in caplog.text


def test_unreadable_after_the_secret_changed(queue, resend, db_session, monkeypatch):
    queue()
    monkeypatch.setattr(settings, "jwt_secret_key", "another-secret-that-is-long-enough")
    messages.send_due()

    assert resend.calls == [] and _only(db_session).status == "failed"


def test_nothing_is_queued_without_an_address_or_a_key(db_session, monkeypatch):
    assert messages.queue(db_session, "test", "", "Hello", ["Text"]) is False
    monkeypatch.setattr(settings, "resend_api_key", "")
    assert messages.queue(db_session, "test", "jane@example.com", "Hello", ["Text"]) is False


@pytest.fixture()
def owner(client, db_session):
    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    return {"Authorization": f"Bearer {member_token(salon, 'owner')}"}


def test_a_dead_email_service_breaks_nothing(client, owner, resend, db_session):
    resend.status = httpx.ConnectTimeout("down")
    answer = client.post("/dashboard/sign-ins", json={"email": "new@example.com", "role": "manager"}, headers=owner)

    assert answer.status_code == 201 and answer.json()["email_sent"] is True  # it is on its way
    assert db_session.query(SalonAdmin).filter_by(email="new@example.com").count() == 1
    assert _only(db_session).status == "waiting"


def test_the_visitor_gets_the_answer_first(client, owner, monkeypatch):
    happened = []

    def post(*args, **kwargs):
        happened.append("email")
        return httpx.Response(200, json={})

    monkeypatch.setattr("app.email.httpx.post", post)
    body = json.dumps({"email": "new@example.com", "role": "manager"}).encode()
    headers = [(b"content-type", b"application/json"), (b"authorization", owner["Authorization"].encode())]
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http", "query_string": b"",
        "path": "/dashboard/sign-ins", "raw_path": b"/dashboard/sign-ins", "headers": headers, "client": ("1.1.1.1", 1), "server": ("x", 80),
    }

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        if message["type"] == "http.response.body" and not message.get("more_body"):
            happened.append("answer")

    asyncio.run(app(scope, receive, send))

    assert happened == ["answer", "email"]


def test_the_job_sends_what_is_waiting_and_forgets_old_ones(client, queue, resend, clock, db_session, monkeypatch):
    monkeypatch.setattr(settings, "cron_secret", "a-secret-for-the-tests")
    resend.status = 500
    queue()
    messages.send_due()
    resend.status = 200
    clock["now"] += timedelta(hours=1)

    assert client.get("/jobs/messages").status_code == 401
    assert client.get("/jobs/messages", headers=SECRET).json() == {"sent": 1, "waiting": 0}

    clock["now"] += timedelta(days=31)
    client.get("/jobs/messages", headers=SECRET)
    assert db_session.query(Message).count() == 0
