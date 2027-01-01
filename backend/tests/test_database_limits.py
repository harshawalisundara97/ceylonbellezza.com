"""CBZ-072: the database may drop a connection, be slow or be busy. Visitors get a clear answer, and soon."""

import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, TimeoutError

from app import database
from app.database import get_db, make_engine
from app.main import app
from tests.conftest import test_engine

URL = test_engine.url.render_as_string(hide_password=False)


@pytest.fixture()
def engine(monkeypatch):
    monkeypatch.setattr(database, "QUERY_SECONDS", 0.5)
    monkeypatch.setattr(database, "LOCK_SECONDS", 0.2)
    monkeypatch.setattr(database, "WAIT_FOR_CONNECTION_SECONDS", 0.2)
    engine = make_engine(URL)
    yield engine
    engine.dispose()


def test_a_dropped_connection_is_replaced(engine):
    with engine.connect() as connection:
        process = connection.execute(text("select pg_backend_pid()")).scalar()
    with test_engine.connect() as other:
        other.execute(text("select pg_terminate_backend(:p)"), {"p": process})
    time.sleep(0.1)

    with engine.connect() as connection:
        assert connection.execute(text("select pg_backend_pid()")).scalar() != process


def test_a_slow_query_is_stopped(engine):
    started = time.monotonic()
    with pytest.raises(OperationalError), engine.connect() as connection:
        connection.execute(text("select pg_sleep(5)"))

    assert time.monotonic() - started < 2


def test_waiting_for_a_lock_ends(engine):
    with test_engine.connect() as other, engine.connect() as connection:
        other.execute(text("select pg_advisory_xact_lock(72)"))
        with pytest.raises(OperationalError):
            connection.execute(text("select pg_advisory_xact_lock(72)"))


def test_the_limits_hold_in_every_transaction(engine):
    with engine.connect() as connection:
        for _ in range(2):
            assert connection.execute(text("show statement_timeout")).scalar() == "500ms"
            assert connection.execute(text("show lock_timeout")).scalar() == "200ms"
            connection.rollback()


def test_a_server_opens_only_so_many_connections(engine):
    held = [engine.connect() for _ in range(database.CONNECTIONS)]
    with pytest.raises(TimeoutError):
        engine.connect()
    for connection in held:
        connection.close()


@pytest.mark.parametrize("sql", ["select pg_sleep(5)", None])
def test_the_visitor_is_told_to_try_again(client, engine, sql):
    def busy():
        if sql is None:
            raise TimeoutError()
        with engine.connect() as connection:
            connection.execute(text(sql))

    app.dependency_overrides[get_db] = busy
    answer = client.get("/salons")

    assert answer.status_code == 503 and answer.headers["Retry-After"]
    assert "try again" in answer.json()["detail"] and answer.json()["request_id"]
