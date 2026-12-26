import argparse
import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.security import generate_api_token, hash_password


def upsert_single_admin(username: str, password: str, replace: bool = False) -> int:
    username = username.strip()
    if not username or not password:
        print("Error: username and password must be non-empty.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        existing_admin = db.scalar(select(User).where(User.is_admin.is_(True)))
        if existing_admin is None:
            # Ensure username is not taken by a regular reader
            collision = db.scalar(select(User).where(User.username == username))
            if collision:
                print(
                    f"Error: username '{username}' is already used by a reader account.",
                    file=sys.stderr,
                )
                return 1
            admin = User(
                username=username,
                email=None,
                display_name="Editor-in-Chief",
                password_hash=hash_password(password),
                is_admin=True,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            print(f"Created admin account '{username}'.")
            return 0

        if existing_admin.username == username:
            existing_admin.password_hash = hash_password(password)
            existing_admin.is_active = True
            db.commit()
            print(f"Admin account '{username}' already exists; password verified/updated.")
            return 0

        if not replace:
            print(
                f"Error: An admin account ('{existing_admin.username}') already exists. "
                "Only one admin account is permitted. Re-run with --replace to replace it.",
                file=sys.stderr,
            )
            return 1

        collision = db.scalar(
            select(User).where(User.username == username, User.id != existing_admin.id)
        )
        if collision:
            print(
                f"Error: username '{username}' is already used by a reader account.",
                file=sys.stderr,
            )
            return 1

        old_name = existing_admin.username
        existing_admin.username = username
        existing_admin.password_hash = hash_password(password)
        existing_admin.is_active = True
        db.commit()
        print(f"Replaced single admin account '{old_name}' with '{username}'.")
        return 0


def main_create_admin() -> None:
    parser = argparse.ArgumentParser(
        prog="create-admin",
        description="Create (or update) the single admin account for The Cedarbrook Lantern.",
    )
    parser.add_argument("username", help="Admin username")
    parser.add_argument("password", help="Admin password")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace the existing single admin account if username differs.",
    )
    args = parser.parse_args()
    raise SystemExit(upsert_single_admin(args.username, args.password, replace=args.replace))


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="lantern-cli",
        description="CLI management utilities for The Cedarbrook Lantern.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("create-admin", help="Create or update the single admin account.")
    p_admin.add_argument("username")
    p_admin.add_argument("password")
    p_admin.add_argument("--replace", action="store_true")

    sub.add_parser("seed", help="Seed articles and categories from ./seed_data (idempotent).")

    p_tok = sub.add_parser("create-admin-token", help="Mint an admin MCP bearer token.")
    p_tok.add_argument("--name", default="CLI Admin Agent")

    args = parser.parse_args()
    if args.command == "create-admin":
        raise SystemExit(upsert_single_admin(args.username, args.password, replace=args.replace))
    if args.command == "seed":
        from app.seed import run_seed
        run_seed()
        raise SystemExit(0)
    if args.command == "create-admin-token":
        with SessionLocal() as db:
            admin = db.scalar(select(User).where(User.is_admin.is_(True)))
            if not admin:
                print("Error: no admin account exists yet. Run create-admin first.", file=sys.stderr)
                raise SystemExit(1)
            _, raw = generate_api_token(db, admin, args.name, scope="admin")
            print(raw)
        raise SystemExit(0)


if __name__ == "__main__":
    main()
