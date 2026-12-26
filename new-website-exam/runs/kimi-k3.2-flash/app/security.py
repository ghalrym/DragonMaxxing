import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Admin, ApiToken, User

ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, hexdigest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), int(iterations))
        return hmac.compare_digest(digest.hex(), hexdigest)
    except (ValueError, AttributeError):
        return False


def generate_token(kind: str = "user") -> str:
    prefix = "cbs_a_" if kind == "admin" else "cbs_u_"
    return prefix + secrets.token_urlsafe(32)


@dataclass
class Principal:
    kind: str  # "user" or "admin"
    id: int
    username: str


def extract_bearer_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("X-API-Key") or None


def touch_and_resolve_token(db: Session, raw_token: str | None) -> Principal | None:
    if not raw_token:
        return None
    record = db.scalar(select(ApiToken).where(ApiToken.token == raw_token))
    if not record:
        return None
    record.last_used_at = datetime.now(timezone.utc)
    db.commit()
    if record.admin_id and record.admin:
        return Principal("admin", record.admin.id, record.admin.username)
    if record.user_id and record.user:
        return Principal("user", record.user.id, record.user.username)
    return None


def current_principal(request: Request, db: Session) -> Principal | None:
    token_principal = touch_and_resolve_token(db, extract_bearer_token(request))
    if token_principal:
        return token_principal
    admin_id = request.session.get("admin_id")
    if admin_id:
        admin = db.get(Admin, admin_id)
        if admin:
            return Principal("admin", admin.id, admin.username)
    user_id = request.session.get("user_id")
    if user_id:
        user = db.get(User, user_id)
        if user:
            return Principal("user", user.id, user.username)
    return None


def current_user(request: Request, db: Session) -> User | None:
    uid = request.session.get("user_id")
    return db.get(User, uid) if uid else None


def current_admin(request: Request, db: Session) -> Admin | None:
    aid = request.session.get("admin_id")
    return db.get(Admin, aid) if aid else None
