from sqlalchemy import create_engine, Engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

# Many short-lived servers share the database, so each keeps few connections. One
# request can need two: its own, and one for the email queue or a job's record.
CONNECTIONS = 5
WAIT_FOR_CONNECTION_SECONDS = 5
QUERY_SECONDS = 15
LOCK_SECONDS = 5


def make_engine(url: str) -> Engine:
    """Passing a limit raises an error that visitors see as a 503: see app/observability.py."""
    engine = create_engine(
        url,
        pool_size=CONNECTIONS,
        max_overflow=0,
        pool_timeout=WAIT_FOR_CONNECTION_SECONDS,
        pool_pre_ping=True,  # replaces connections the database has dropped
        pool_recycle=300,
        connect_args={"connect_timeout": 5},
    )
    limits = f"SET LOCAL statement_timeout = {round(QUERY_SECONDS * 1000)}; SET LOCAL lock_timeout = {round(LOCK_SECONDS * 1000)}"

    # For each transaction, because a connection pooler between us and the database
    # can refuse settings at the start, or pass them on to someone else.
    @event.listens_for(engine, "begin")
    def _limit(connection) -> None:
        connection.exec_driver_sql(limits)

    return engine


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
