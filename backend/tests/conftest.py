import os
import uuid

os.environ.setdefault("DATABASE_URL", "postgresql://ceylon:ceylon@localhost:5432/ceylon_bellezza")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-only-used-by-the-tests")

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.dependencies import session_token
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import PlatformAdmin, SalonAdmin, SalonHours
from tests.database_guard import safe_test_database_url

# Must stay before create_engine: db_session drops every table in this database.
test_engine = create_engine(safe_test_database_url(settings.test_database_url, settings.database_url))
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def only_the_test_database(monkeypatch):
    """The queue and the watch on scheduled work open their own connections. Kept apart from `outbox`, which some tests replace."""
    monkeypatch.setattr("app.messages.SessionLocal", TestSessionLocal)
    monkeypatch.setattr("app.job_watch.SessionLocal", TestSessionLocal)
    monkeypatch.setattr("app.job_watch._next_look", float("inf"))  # only where a test asks for it


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Collects emails instead of sending them, even if the developer's .env has a real key."""
    sent = []

    def post(url, *, headers, json, timeout):
        sent.append(json)
        return httpx.Response(200, json={"id": "test"})

    monkeypatch.setattr(settings, "resend_api_key", "test-key")
    monkeypatch.setattr("app.email.httpx.post", post)
    return sent


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=test_engine)
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def own_sessions(client):
    """A session for each request, closed after it, as in the real app. The shared one would show unsaved changes."""

    def own_session():
        with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = own_session


def open_every_day(db_session, salon, start="08:00", end="20:00"):
    """Give a salon opening hours, without which it takes no online bookings."""
    db_session.add_all(
        SalonHours(salon_id=salon.id, day_of_week=day, start_time=start, end_time=end) for day in range(7)
    )
    db_session.commit()


def _token_for(model, **values) -> str:
    """Tokens only work for accounts that exist, so this adds one if needed."""
    with TestSessionLocal() as session:
        account = session.query(model).filter_by(**values).first()
        if account is None:
            account = model(email=f"{uuid.uuid4()}@example.com", password_hash="x", **values)
            session.add(account)
            session.commit()
        return session_token(account)


def owner_token(salon) -> str:
    return _token_for(SalonAdmin, salon_id=salon.id, role="owner")


def member_token(salon, role, staff_id=None) -> str:
    return _token_for(SalonAdmin, salon_id=salon.id, role=role, staff_id=staff_id)


def platform_token() -> str:
    return _token_for(PlatformAdmin, two_step_secret="set up")  # without it the console stays closed
