"""Change the password of an existing platform or salon admin.

    cd backend
    PYTHONPATH=. .venv/bin/python scripts/rotate_admin_password.py platform someone@example.com
    PYTHONPATH=. .venv/bin/python scripts/rotate_admin_password.py salon someone@example.com

It changes the database in DATABASE_URL. The password is typed at a hidden
prompt: it is never printed, logged or accepted as an argument.
"""

import argparse
import getpass
import sys

from sqlalchemy.engine import make_url

from app.auth.security import hash_password
from app.config import settings
from app.database import SessionLocal
from app.models import PlatformAdmin, SalonAdmin
from scripts.demo_guard import password_problem

ACCOUNT_TYPES = {"platform": PlatformAdmin, "salon": SalonAdmin}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Change an admin password.")
    parser.add_argument("account_type", choices=sorted(ACCOUNT_TYPES))
    parser.add_argument("email")
    args = parser.parse_args(argv)
    model = ACCOUNT_TYPES[args.account_type]

    db = SessionLocal()
    try:
        admin = db.query(model).filter(model.email == args.email).first()
        if admin is None:
            sys.exit(f"No {args.account_type} admin has that email. Nothing was changed.")

        print(f"Database host: {make_url(settings.database_url).host or 'local'}")
        password = getpass.getpass("New password: ")
        problem = password_problem(password)
        if problem:
            sys.exit(f"The password {problem}. Nothing was changed.")
        if getpass.getpass("Repeat new password: ") != password:
            sys.exit("The passwords do not match. Nothing was changed.")

        admin.password_hash = hash_password(password)
        db.commit()
    finally:
        db.close()
    print(
        "Password changed. Anyone already signed in stays signed in for up to "
        f"{settings.access_token_expire_minutes} minutes."
    )


if __name__ == "__main__":
    main()
