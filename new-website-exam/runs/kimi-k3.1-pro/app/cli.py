import argparse

from .database import SessionLocal
from .models import User
from .security import hash_password


def create_admin(username: str, password: str) -> User:
    db = SessionLocal()
    try:
        existing_admin = db.query(User).filter(User.role == "admin").first()
        if existing_admin and existing_admin.username != username.lower():
            raise SystemExit(f"An administrator already exists: {existing_admin.username}. Only one admin account is permitted.")
        existing = db.query(User).filter(User.username == username.lower()).first()
        if existing and existing.role != "admin":
            raise SystemExit("That username belongs to a reader account.")
        user = existing_admin or existing
        if user:
            user.password_hash = hash_password(password)
            user.email = user.email or f"{username.lower()}@cedarbrook.signal"
            user.is_active = True
            message = "Administrator credentials updated"
        else:
            user = User(
                username=username.lower(),
                email=f"{username.lower()}@cedarbrook.signal",
                password_hash=hash_password(password),
                role="admin",
            )
            db.add(user)
            message = "Administrator created"
        db.commit()
        db.refresh(user)
        print(f"{message}: {user.username}")
        return user
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="The Cedarbrook Signal administration tools")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create = subparsers.add_parser("create-admin", help="Create or update the single administrator account")
    create.add_argument("username")
    create.add_argument("password")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.username, args.password)


if __name__ == "__main__":
    main()
