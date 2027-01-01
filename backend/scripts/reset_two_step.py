"""Let an operator who lost both their phone and their recovery codes sign in again.

    cd backend
    PYTHONPATH=. .venv/bin/python scripts/reset_two_step.py someone@example.com --reason "Lost phone, checked by video call"

Only someone with the database's address and password can run it. There is no way to
do this from the site. It changes the database in DATABASE_URL: two-step sign-in is removed, every session
of the account ends, and the activity log says who ran this (the name they use on
their computer) and why. The next sign-in needs only the
password and leads to setting it up again. Be sure who is asking before you run it.
"""

import argparse
import getpass
import sys

from sqlalchemy.engine import make_url

from app import audit, two_step
from app.config import settings
from app.database import SessionLocal
from app.models import PlatformAdmin


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Remove an operator's two-step sign-in.")
    parser.add_argument("email")
    parser.add_argument("--reason", required=True, help="why, and how you know who is asking")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        admin = db.query(PlatformAdmin).filter(PlatformAdmin.email == args.email).with_for_update().first()
        if admin is None:
            sys.exit("No operator has that email. Nothing was changed.")
        print(f"Database host: {make_url(settings.database_url).host or 'local'}")
        if input("Type the email again to remove two-step sign-in: ").strip() != args.email:
            sys.exit("That is a different email. Nothing was changed.")
        two_step.turn_off(admin)
        who = {"role": "command", "id": str(admin.id), "email": getpass.getuser()}
        audit.record(db, who, "account.two_step_reset", f"{admin.email}: {args.reason}")
        db.commit()
    print("Two-step sign-in is removed. They should sign in and set it up again now.")


if __name__ == "__main__":
    main()
