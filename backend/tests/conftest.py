import os

os.environ.setdefault("DATABASE_URL", "postgresql://ceylon:ceylon@localhost:5432/ceylon_bellezza")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-only-used-by-the-tests")

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import SalonHours
from tests.database_guard import safe_test_database_url

# Must stay before create_engine: db_session drops every table in this database.
test_engine = create_engine(safe_test_database_url(settings.test_database_url, settings.database_url))
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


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


def open_every_day(db_session, salon, start="08:00", end="20:00"):
    """Give a salon opening hours, without which it takes no online bookings."""
    db_session.add_all(
        SalonHours(salon_id=salon.id, day_of_week=day, start_time=start, end_time=end) for day in range(7)
    )
    db_session.commit()
