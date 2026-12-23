"""Safety checks shared by the demo seed scripts."""

import os
import secrets
import sys

from sqlalchemy.engine import make_url

ALLOW_FLAG = "ALLOW_DEMO_SEED"
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_BYTES = 72  # bcrypt ignores everything after this
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _split(value) -> list[str]:
    values = [value] if isinstance(value, str) else list(value or [])
    return [part.strip() for item in values for part in item.split(",") if part.strip()]


def is_local_database(database_url: str) -> bool:
    """True only if every host the PostgreSQL driver could use is this machine.

    The host can also come from the URL's query string or from PG* variables,
    so those are checked too. A tunnel to a remote database cannot be detected,
    which is why the explicit flag is needed as well.
    """
    url = make_url(database_url)
    if "service" in url.query or os.environ.get("PGSERVICE"):
        return False
    hosts = _split(url.host) + _split(url.query.get("host")) + _split(url.query.get("hostaddr"))
    if not hosts:
        hosts = _split(os.environ.get("PGHOST"))
    hosts += _split(os.environ.get("PGHOSTADDR"))
    return all(host.lower() in LOCAL_HOSTS or host.startswith("/") for host in hosts)


def require_demo_database(database_url: str) -> None:
    """Stop the script unless demo data was asked for and the database is local."""
    if not is_local_database(database_url):
        sys.exit("Refused: demo data can only be written to a database on this computer. Nothing was changed.")
    if os.environ.get(ALLOW_FLAG, "").strip().lower() != "true":
        sys.exit(f"Refused: set {ALLOW_FLAG}=true to write demo data to your local database. Nothing was changed.")


def password_problem(password: str) -> str | None:
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"must have at least {MIN_PASSWORD_LENGTH} characters"
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        return f"must be at most {MAX_PASSWORD_BYTES} bytes long"
    return None


def demo_password(variable: str) -> tuple[str, bool]:
    """Return (password, generated), from the environment or newly generated."""
    password = os.environ.get(variable, "")
    if not password:
        return secrets.token_urlsafe(16), True
    problem = password_problem(password)
    if problem:
        sys.exit(f"Refused: {variable} {problem}. Nothing was changed.")
    return password, False
