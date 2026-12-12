"""
create_admin.py
---------------
Create an administrator account, or promote an existing account to administrator.

HOW TO RUN (from the project root):
  python scripts/create_admin.py

The password is typed at a hidden prompt; it is never passed on the command line.
Promoting an existing account keeps its password and conversations.
"""

import getpass
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from pydantic import ValidationError

from backend import crud, schemas
from backend.database import SessionLocal, init_db


def main() -> int:
    init_db()
    email = input("Administrator email: ").strip()
    db = SessionLocal()
    try:
        user = crud.get_user_by_email(db, email)
        if user:
            if user.is_admin:
                print(f"{user.email} is already an administrator.")
                return 0
            answer = input(f"{user.email} exists. Promote it to administrator? [y/N] ")
            if answer.strip().lower() != "y":
                print("Nothing changed.")
                return 1
            user.is_admin = True
            db.commit()
            print(f"{user.email} is now an administrator.")
            return 0

        name = input("Name: ")
        password = getpass.getpass("Password (min 6 characters): ")
        if password != getpass.getpass("Repeat password: "):
            print("The passwords do not match.")
            return 1
        try:
            payload = schemas.UserRegister(email=email, username=name, password=password)
        except ValidationError as exc:
            for error in exc.errors():
                print(f"{error['loc'][-1]}: {error['msg']}")
            return 1

        user = crud.create_user(db, payload.email, payload.username, payload.password, is_admin=True)
        print(f"Administrator {user.email} created.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
