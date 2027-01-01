"""CBZ-074: the operator hears once when scheduled work stops, and the console shows the last runs."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app import job_watch, messages
from app.config import settings
from app.models import JobRun
from tests.conftest import member_token, platform_token

SECRET = {"Authorization": "Bearer a-secret-for-the-tests"}


@pytest.fixture(autouse=True)
def clock(db_session, monkeypatch):
    now = {"now": datetime.now(timezone.utc)}
    monkeypatch.setattr(settings, "cron_secret", "a-secret-for-the-tests")
    monkeypatch.setattr(settings, "alert_email", "team@example.com")
    monkeypatch.setattr(job_watch, "_now", lambda: now["now"])
    monkeypatch.setattr(messages, "_now", lambda: now["now"])
    return now


@pytest.fixture()
def run(client):
    return lambda job="reminders": client.get(f"/jobs/{job}", headers=SECRET)


@pytest.fixture()
def console(client):
    def _read():
        answer = client.get("/admin/system", headers={"Authorization": f"Bearer {platform_token()}"}).json()
        return {job["name"]: job for job in answer["jobs"]}, answer["emails"]

    return _read


def test_a_late_job_is_reported_once(run, clock, outbox):
    assert run().status_code == 200
    clock["now"] += timedelta(hours=25)
    job_watch.check()
    assert outbox == []

    clock["now"] += timedelta(hours=2)
    job_watch.check()
    job_watch.check()
    assert len(outbox) == 1 and outbox[0]["to"] == "team@example.com"
    assert "reminders" in outbox[0]["text"].lower()


def test_a_job_that_never_ran_is_reported_too(clock, outbox):
    job_watch.check()
    clock["now"] += timedelta(hours=27)
    job_watch.check()

    assert len(outbox) == 1


def test_a_recovered_job_is_reported_again_when_it_stops_again(run, clock, outbox, console):
    run()
    for _ in range(2):
        clock["now"] += timedelta(hours=27)
        job_watch.check()
        assert console()[0]["reminders"]["state"] == "late"
        run()
        assert console()[0]["reminders"]["state"] == "ok"

    assert len(outbox) == 2


def test_a_failed_run_is_not_a_good_one(run, clock, outbox, console, monkeypatch):
    run()
    good = console()[0]["reminders"]["last_good_at"]
    monkeypatch.setattr(settings, "alert_email", "")  # the error itself is reported elsewhere
    monkeypatch.setattr("app.messages.send_due", lambda **kwargs: 1 / 0)
    clock["now"] += timedelta(hours=20)
    assert run().status_code == 500

    job = console()[0]["reminders"]
    assert job["state"] == "failed" and job["last_good_at"] == good and job["last_failed_at"] is not None


def test_several_servers_report_once(run, clock, outbox):
    run()
    clock["now"] += timedelta(hours=27)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: job_watch.check(), range(4)))

    assert len(outbox) == 1


def test_work_that_was_never_set_up_is_not_late(run, clock, outbox, console, monkeypatch):
    run()
    clock["now"] += timedelta(hours=20)
    run()
    job_watch.check()
    assert console()[0]["messages"]["state"] == "off"  # optional: see docs/RELEASE.md

    monkeypatch.setattr(settings, "cron_secret", "")
    clock["now"] += timedelta(hours=100)
    job_watch.check()
    assert outbox == [] and console()[0]["reminders"]["state"] == "off"


def test_the_frequent_job_is_watched_once_it_has_run(run, clock, outbox):
    run("messages")
    clock["now"] += timedelta(hours=2)
    job_watch.check()

    assert len(outbox) == 1


def test_without_an_address_the_console_still_shows_it(run, clock, outbox, console, monkeypatch):
    run()
    monkeypatch.setattr(settings, "alert_email", "")
    clock["now"] += timedelta(hours=27)
    job_watch.check()

    assert outbox == [] and console()[0]["reminders"]["state"] == "late"


def test_ordinary_requests_look_now_and_then(client, monkeypatch):
    looked = []
    monkeypatch.setattr(job_watch, "check", lambda: looked.append(1))
    monkeypatch.setattr(job_watch, "_next_look", 0.0)
    for _ in range(3):
        assert client.get("/health").status_code == 200

    assert len(looked) == 1


def test_a_failing_check_breaks_nothing(client, monkeypatch):
    monkeypatch.setattr(job_watch, "check", lambda: 1 / 0)
    monkeypatch.setattr(job_watch, "_next_look", 0.0)

    assert client.get("/health").status_code == 200


def test_the_console_counts_emails(console, db_session, clock, monkeypatch):
    messages.queue(db_session, "test", "a@example.com", "Hello", ["Text"])
    messages.queue(db_session, "test", "b@example.com", "Hello", ["Text"], useful_for=timedelta(0))
    db_session.commit()
    monkeypatch.setattr("app.email.deliver", lambda *args, **kwargs: False)
    messages.send_due()

    assert console()[1] == {"waiting": 1, "given_up": 1}


def test_only_for_operators(client, db_session):
    from app.models import Salon

    salon = Salon(slug="one", name="One", category="unisex", address="1 Main St", city="Colombo")
    db_session.add(salon)
    db_session.commit()
    headers = {"Authorization": f"Bearer {member_token(salon, 'owner')}"}

    assert client.get("/admin/system").status_code == 401
    assert client.get("/admin/system", headers=headers).status_code == 401
    assert db_session.query(JobRun).count() == 0