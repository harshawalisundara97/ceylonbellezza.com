"""Stops the test suite from running against a real database.

The suite drops every table after each test, so this runs before any engine
is created. Error messages never include the URL, which contains a password.
"""

import re

from sqlalchemy.engine import URL, make_url

# "test" must be a whole word: ceylon_bellezza_test is accepted, latest_data is not.
TEST_NAME = re.compile(r"(?:[\w-]*[_-])?test(?:[_-][\w-]*)?", re.IGNORECASE)


class UnsafeTestDatabase(RuntimeError):
    pass


def _name(url: URL) -> str:
    # The driver lets "?dbname=" in the query string override the name in the path.
    name = url.query.get("dbname", url.database)
    return name if isinstance(name, str) else ""


def _target(url: URL) -> tuple:
    host = str(url.query.get("host", url.host) or "localhost").lower()
    if host in {"127.0.0.1", "::1"}:
        host = "localhost"
    # Neon serves one database under two hosts, with and without "-pooler".
    host = host.replace("-pooler.", ".", 1)
    return host, str(url.query.get("port", url.port) or 5432), _name(url)


def safe_test_database_url(test_database_url: str, database_url: str) -> str:
    """Return the test database URL, or raise UnsafeTestDatabase."""
    if not test_database_url.strip():
        raise UnsafeTestDatabase(
            "TEST_DATABASE_URL is not set. The tests delete every table, so they need their own database. "
            "See 'Tests' in README.md."
        )
    url = make_url(test_database_url)
    if "service" in url.query or not TEST_NAME.fullmatch(_name(url)):
        raise UnsafeTestDatabase(
            "TEST_DATABASE_URL must name a database with 'test' as a separate word, such as "
            "ceylon_bellezza_test. The tests delete every table in it."
        )
    if _target(url) == _target(make_url(database_url)):
        raise UnsafeTestDatabase(
            "TEST_DATABASE_URL and DATABASE_URL point to the same database. The tests delete every table in it."
        )
    return test_database_url
