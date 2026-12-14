"""Assign a global role to an existing account from the server terminal."""

import argparse

from sqlalchemy import select

from app.database import SessionLocal
from app.models.users import User


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--role", required=True, choices=("user", "developer"))
    args = parser.parse_args()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email))
        if user is None:
            parser.error("No account found for that email")
        user.role = args.role
        db.commit()
        print(f"Assigned {args.role} role to {user.email}")


if __name__ == "__main__":
    main()
