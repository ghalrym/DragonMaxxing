import argparse
import sys
from sqlalchemy import select

from app.database import SessionLocal
from app.models import ApiToken, User
from app.security import decrypt_api_token, hash_password, issue_api_token


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="create-admin",
        description=(
            "Configure the single Pressroom Administrator account for The Cedarbrook Lantern. "
            "Only one admin account may exist."
        ),
    )
    parser.add_argument("username", help="Admin username")
    parser.add_argument("password", help="Admin password")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace/update the existing single admin account credentials if one already exists.",
    )
    parser.add_argument(
        "--if-not-exists",
        action="store_true",
        help="Exit cleanly with status 0 if an admin account is already configured.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    username = args.username.strip()
    password = args.password

    if not username:
        print("Error: Admin username cannot be empty.", file=sys.stderr)
        return 1
    if not password:
        print("Error: Admin password cannot be empty.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        existing_admin = db.scalar(select(User).where(User.is_admin.is_(True)))

        if existing_admin is not None:
            if args.if_not_exists:
                active_token = db.scalar(
                    select(ApiToken).where(
                        ApiToken.user_id == existing_admin.id, ApiToken.is_active.is_(True)
                    )
                )
                if active_token is None:
                    issue_api_token(db, existing_admin, name="Pressroom Admin MCP Key")
                print(f"Admin account '{existing_admin.username}' is already set up and ready.")
                return 0

            if existing_admin.username.lower() == username.lower() and not args.replace:
                existing_admin.password_hash = hash_password(password)
                db.commit()
                active_token = db.scalar(
                    select(ApiToken).where(
                        ApiToken.user_id == existing_admin.id, ApiToken.is_active.is_(True)
                    )
                )
                if active_token is None:
                    _, raw_tok = issue_api_token(db, existing_admin, name="Pressroom Admin MCP Key")
                else:
                    raw_tok = decrypt_api_token(active_token.token_encrypted)
                print(
                    f"Updated credentials for sole admin account '{existing_admin.username}'. "
                    f"Active Admin MCP Token: {raw_tok}"
                )
                return 0

            if not args.replace:
                print(
                    f"Error: Only one admin account is permitted (existing admin: '{existing_admin.username}'). "
                    "Pass --replace to update/replace the sole admin account.",
                    file=sys.stderr,
                )
                return 1

            conflicting_user = db.scalar(
                select(User).where(User.username == username, User.id != existing_admin.id)
            )
            if conflicting_user is not None:
                print(
                    f"Error: Username '{username}' is already taken by an existing reader account.",
                    file=sys.stderr,
                )
                return 1

            old_username = existing_admin.username
            existing_admin.username = username
            existing_admin.password_hash = hash_password(password)
            existing_admin.display_name = f"{username.title()} · Chief Editor"
            db.commit()
            db.refresh(existing_admin)

            active_token = db.scalar(
                select(ApiToken).where(
                    ApiToken.user_id == existing_admin.id, ApiToken.is_active.is_(True)
                )
            )
            if active_token is None:
                _, raw_tok = issue_api_token(db, existing_admin, name="Pressroom Admin MCP Key")
            else:
                raw_tok = decrypt_api_token(active_token.token_encrypted)

            print(
                f"Replaced sole admin account ('{old_username}' -> '{existing_admin.username}'). "
                f"Active Admin MCP Token: {raw_tok}"
            )
            return 0

        # No admin account exists yet
        conflicting_reader = db.scalar(select(User).where(User.username == username))
        if conflicting_reader is not None:
            print(
                f"Error: Username '{username}' is already registered as a non-admin reader account.",
                file=sys.stderr,
            )
            return 1

        admin_user = User(
            username=username,
            display_name="Chief Editor · Pressroom",
            password_hash=hash_password(password),
            is_admin=True,
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)

        _, raw_token = issue_api_token(db, admin_user, name="Pressroom Admin MCP Key")
        print(f"Created sole admin account '{admin_user.username}'.")
        print(f"Admin MCP HTTP Token provisioned: {raw_token}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
