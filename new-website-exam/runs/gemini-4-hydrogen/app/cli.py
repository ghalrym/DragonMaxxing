import argparse
import sys
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import User
from app.security import generate_mcp_token, hash_password
from app.services.seed import seed_database


def upsert_single_admin(
    db: Session,
    username: str,
    password: str,
    *,
    replace: bool = False,
    ignore_if_exists: bool = False,
) -> tuple[User, str]:
    """Create the single admin account or enforce the single-admin invariant."""
    existing_admin = db.scalar(select(User).where(User.is_admin.is_(True)))

    if existing_admin is not None:
        if ignore_if_exists:
            return existing_admin, "exists"
        if existing_admin.username == username:
            existing_admin.hashed_password = hash_password(password)
            db.commit()
            db.refresh(existing_admin)
            return existing_admin, "updated"
        if not replace:
            raise RuntimeError(
                f"An admin account ('{existing_admin.username}') already exists. "
                "Only one admin account is allowed. Pass --replace to replace it."
            )
        existing_admin.username = username
        existing_admin.hashed_password = hash_password(password)
        existing_admin.mcp_token = generate_mcp_token(is_admin=True)
        db.commit()
        db.refresh(existing_admin)
        return existing_admin, "replaced"

    # Also ensure username isn't already taken by a regular user
    clash = db.scalar(select(User).where(User.username == username))
    if clash is not None:
        raise RuntimeError(f"Username '{username}' is already taken by a reader account.")

    admin = User(
        username=username,
        display_name="Newsroom Editor",
        hashed_password=hash_password(password),
        is_admin=True,
        is_active=True,
        mcp_token=generate_mcp_token(is_admin=True),
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin, "created"


def create_admin_main(argv: list[str] | None = None) -> int:
    """Entry point for `create-admin <user> <pass>` CLI tool."""
    parser = argparse.ArgumentParser(
        prog="create-admin",
        description="Create the single admin account for The Cedarbrook Dispatch.",
    )
    parser.add_argument("username", help="Admin username")
    parser.add_argument("password", help="Admin password")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace the existing single admin account if one already exists",
    )
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        try:
            admin, status_msg = upsert_single_admin(
                db, args.username, args.password, replace=args.replace
            )
            print(f"Admin account '{admin.username}' {status_msg}.")
            return 0
        except RuntimeError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_create = subparsers.add_parser("create-admin")
    p_create.add_argument("username")
    p_create.add_argument("password")
    p_create.add_argument("--replace", action="store_true")

    p_ensure = subparsers.add_parser("ensure-default-admin")
    p_ensure.add_argument("username")
    p_ensure.add_argument("password")

    p_seed = subparsers.add_parser("seed")
    p_seed.add_argument("--force", action="store_true")

    args = parser.parse_args()

    with SessionLocal() as db:
        if args.command == "create-admin":
            try:
                admin, status_msg = upsert_single_admin(
                    db, args.username, args.password, replace=args.replace
                )
                print(f"Admin account '{admin.username}' {status_msg}.")
                return 0
            except RuntimeError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
        elif args.command == "ensure-default-admin":
            admin, status_msg = upsert_single_admin(
                db, args.username, args.password, ignore_if_exists=True
            )
            print(f"Default admin '{admin.username}' ({status_msg}).")
            return 0
        elif args.command == "seed":
            count = seed_database(db, force=args.force)
            print(f"Seeded {count} articles.")
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
