import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Admin, ApiToken
from app.security import generate_token, hash_password


def ensure_admin_token(db, admin: Admin) -> ApiToken:
    existing = db.scalar(
        select(ApiToken).where(ApiToken.admin_id == admin.id, ApiToken.label == "Admin primary key").limit(1)
    )
    if existing:
        return existing
    token = ApiToken(token=generate_token("admin"), label="Admin primary key", admin_id=admin.id)
    db.add(token)
    db.commit()
    db.refresh(token)
    return token


def create_or_update_admin(username: str, password: str) -> None:
    username = username.strip()
    if not username or not password:
        raise SystemExit("Usage: create-admin user pass (both username and password are required)")
    db = SessionLocal()
    try:
        admins = db.scalars(select(Admin).order_by(Admin.id)).all()
        if not admins:
            admin = Admin(username=username, password_hash=hash_password(password))
            db.add(admin)
            db.commit()
            db.refresh(admin)
            ensure_admin_token(db, admin)
            print(f"Created sole admin account '{username}'.")
        else:
            admin = admins[0]
            admin.username = username
            admin.password_hash = hash_password(password)
            db.commit()
            db.refresh(admin)
            ensure_admin_token(db, admin)
            print(f"Admin account synced: '{username}' (single-admin policy enforced; {len(admins)} admin row(s) checked).")
            for extra in admins[1:]:
                db.delete(extra)
            db.commit()
    finally:
        db.close()


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "create-admin":
        args = args[1:]
    if len(args) != 2 or args[0] in ("-h", "--help"):
        print("Usage: create-admin <username> <password>", file=sys.stderr)
        raise SystemExit(0 if args and args[0] in ("-h", "--help") else 2)
    create_or_update_admin(args[0], args[1])


if __name__ == "__main__":
    main()
