import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.database_guard import UnsafeTestDatabase, safe_test_database_url

MAIN_URL = "postgresql://user:hidden-pw@db.example.com/app"


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://user:pw@localhost:5432/ceylon_bellezza_test",
        "postgresql://user:pw@localhost/test",
        "postgresql://user:pw@localhost/test_ceylon",
        "postgresql://user:pw@localhost/ceylon-test-2",
        "postgresql://user:pw@db.example.com/app_test",
        "postgresql:///app_test?host=/var/run/postgresql",
    ],
)
def test_marked_test_databases_are_accepted(url):
    assert safe_test_database_url(url, MAIN_URL) == url


@pytest.mark.parametrize("url", ["", "   "])
def test_missing_url_is_refused(url):
    with pytest.raises(UnsafeTestDatabase, match="not set"):
        safe_test_database_url(url, MAIN_URL)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://user:hidden-pw@db.example.com/app",
        "postgresql://user:hidden-pw@localhost/ceylon_bellezza",
        "postgresql://user:hidden-pw@localhost/latest_data",
        "postgresql://user:hidden-pw@localhost/contest",
        "postgresql://test:hidden-pw@test.example.com/app",
        "postgresql://user:hidden-pw@localhost",
        "postgresql://user:hidden-pw@localhost/app_test?dbname=app",
        "postgresql://user:hidden-pw@localhost/app_test?service=production",
    ],
)
def test_unmarked_databases_are_refused_without_showing_the_url(url):
    with pytest.raises(UnsafeTestDatabase, match="separate word") as refused:
        safe_test_database_url(url, MAIN_URL)
    assert "hidden-pw" not in str(refused.value)


@pytest.mark.parametrize(
    "test_url, main_url",
    [
        ("postgresql://u:pw@localhost/app_test", "postgresql://u:pw@localhost/app_test"),
        ("postgresql://u:pw@localhost/app_test", "postgresql://other:pw2@127.0.0.1:5432/app_test"),
        ("postgresql://u:pw@ep-one.neon.example/app_test", "postgresql://u:pw@ep-one-pooler.neon.example/app_test"),
    ],
)
def test_the_main_database_is_refused_even_if_marked(test_url, main_url):
    with pytest.raises(UnsafeTestDatabase, match="same database"):
        safe_test_database_url(test_url, main_url)


@pytest.mark.parametrize("test_url", ["", MAIN_URL])
def test_pytest_stops_before_running_any_test(test_url):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "tests/test_health.py"],
        cwd=Path(__file__).parent.parent,
        env={**os.environ, "DATABASE_URL": MAIN_URL, "TEST_DATABASE_URL": test_url},
        capture_output=True,
        text=True,
        timeout=60,
    )
    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "UnsafeTestDatabase" in output
    assert "passed" not in output
    assert "hidden-pw" not in output
