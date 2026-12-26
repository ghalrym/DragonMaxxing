import argparse
import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.security import hash_password
from app.seed import seed_database


def create_admin_account(
    username: str,
    password: str,
    *,
    if_not_exists: bool = False,
    replace: bool = False,
) -> tuple[int, str]:
    clean_user = username.strip()
    if not clean_user:
        return 1, "Error: Username cannot be empty."
    if not password:
        return 1, "Error: Password cannot be empty."

    with SessionLocal() as db:
        existing_admin = db.scalar(select(User).where(User.is_admin.is_(True)))

        if existing_admin is not None:
            if if_not_exists:
                return 0, f"Admin account '{existing_admin.username}' already exists. Skipping."
            if not replace:
                return (
                    1,
                    f"Error: An admin account ('{existing_admin.username}') already exists. "
                    "Only one admin account is allowed. Pass --replace to replace it.",
                )

            conflict = db.scalar(
                select(User).where(User.username == clean_user, User.id != existing_admin.id)
            )
            if conflict is not None:
                return (
                    1,
                    f"Error: Username '{clean_user}' is already taken by a reader account.",
                )
            existing_admin.username = clean_user
            existing_admin.password_hash = hash_password(password)
            db.commit()
            return 0, f"Admin account updated to username '{clean_user}'."

        conflict = db.scalar(select(User).where(User.username == clean_user))
        if conflict is not None:
            return 1, f"Error: Username '{clean_user}' is already taken by a reader account."

        admin = User(
            username=clean_user,
            display_name="Chief Editor",
            password_hash=hash_password(password),
            is_admin=True,
            preferred_categories=[],
        )
        db.add(admin)
        db.commit()
        return 0, f"Admin account '{clean_user}' created successfully."


def create_admin_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="create-admin",
        description="Create the single admin account for The Cedarbrook Lantern.",
    )
    parser.add_argument("username", help="Admin username")
    parser.add_argument("password", help="Admin password")
    parser.add_argument(
        "--if-not-exists",
        action="store_true",
        help="Exit 0 without error if an admin account already exists.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace the existing single admin account's username and password.",
    )
    args = parser.parse_args(argv)
    code, message = create_admin_account(
        args.username,
        args.password,
        if_not_exists=args.if_not_exists,
        replace=args.replace,
    )
    stream = sys.stdout if code == 0 else sys.stderr
    print(message, file=stream)
    raise SystemExit(code)


def seed_main() -> None:
    with SessionLocal() as db:
        result = seed_database(db)
    print(
        f"[Cedarbrook Lantern] Seed complete: "
        f"{result['categories_created']} categories created, "
        f"{result['articles_created']} articles created, "
        f"{result['images_copied']} images copied."
    )


if __name__ == "__main__":
    create_admin_main()
