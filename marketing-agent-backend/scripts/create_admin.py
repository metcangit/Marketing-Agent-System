import argparse
import getpass

from sqlalchemy import select

from app.auth import hash_password
from app.db import control_session
from app.models.saas_user import SaasUser


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the initial SaaS administrator")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--password", help=argparse.SUPPRESS)
    args = parser.parse_args()

    email = args.email.strip().lower()
    password = args.password or getpass.getpass("Admin password: ")
    db = control_session()
    try:
        if db.execute(select(SaasUser.id).where(SaasUser.email == email)).scalar_one_or_none():
            raise SystemExit(f"User already exists: {email}")
        user = SaasUser(
            email=email,
            full_name=args.name.strip(),
            password_hash=hash_password(password),
            role="super_admin",
            tenant_schema=None,
        )
        db.add(user)
        db.commit()
        print(f"Super administrator created: {email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
