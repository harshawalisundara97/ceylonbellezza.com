from pathlib import Path

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.main import app

NEWEST = ScriptDirectory(str(Path(__file__).resolve().parent.parent / "alembic")).get_current_head()


@pytest.fixture()
def database_at(db_session):
    def set_revision(revision):
        # Not committed, so the database is as before when the test's session closes.
        db_session.execute(text("DROP TABLE IF EXISTS alembic_version"))
        db_session.execute(text("CREATE TABLE alembic_version (version_num varchar(32) NOT NULL)"))
        db_session.execute(text("INSERT INTO alembic_version VALUES (:revision)"), {"revision": revision})

    return set_revision


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_when_the_database_is_at_the_newest_migration(client, database_at, monkeypatch):
    """Also fails when a migration was added without changing DATABASE_REVISION."""
    monkeypatch.setattr(settings, "vercel_git_commit_sha", "abc1234")
    database_at(NEWEST)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "commit": "abc1234"}


def test_commit_is_unknown_outside_vercel(client, database_at, monkeypatch):
    monkeypatch.setattr(settings, "vercel_git_commit_sha", "")
    database_at(NEWEST)

    assert client.get("/health/ready").json()["commit"] == "unknown"


def test_not_ready_when_the_database_is_at_an_older_revision(client, database_at, monkeypatch):
    monkeypatch.setattr(settings, "vercel_git_commit_sha", "abc1234")
    database_at("7e0680c5dc8b")

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "database is at another revision", "commit": "abc1234"}


def test_not_ready_when_the_database_is_down_and_says_nothing_secret(client, monkeypatch, caplog):
    monkeypatch.setattr(settings, "vercel_git_commit_sha", "abc1234")
    nowhere = create_engine("postgresql://secret-user:secret-password@127.0.0.1:1/secret-name")

    def database_down():
        with Session(nowhere) as session:
            yield session

    app.dependency_overrides[get_db] = database_down

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "database did not answer", "commit": "abc1234"}
    failures = [record for record in caplog.records if record.message == "readiness check failed"]
    assert len(failures) == 1
    assert "OperationalError" in failures[0].fields["error"]
    assert "secret" not in str(failures[0].__dict__)
    assert client.get("/health").status_code == 200
