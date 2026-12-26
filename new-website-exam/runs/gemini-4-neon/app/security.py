import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ApiToken, User


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user: User, expires_minutes: int | None = None) -> str:
    expire_delta = timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "is_admin": user.is_admin,
        "iat": int(now.timestamp()),
        "exp": int((now + expire_delta).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def hash_api_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_api_token(user: User, name: str, db: Session) -> tuple[ApiToken, str]:
    role_tag = "adm" if user.is_admin else "usr"
    raw_secret = secrets.token_urlsafe(32)
    raw_token = f"cb_{role_tag}_{raw_secret}"
    prefix = raw_token[:16]
    token_obj = ApiToken(
        user_id=user.id,
        name=name.strip() or "AI Agent Key",
        token_prefix=prefix,
        token_hash=hash_api_token(raw_token),
        is_active=True,
    )
    db.add(token_obj)
    db.commit()
    db.refresh(token_obj)
    return token_obj, raw_token


def resolve_user_from_token_str(raw_token: str, db: Session) -> User | None:
    if not raw_token:
        return None
    if raw_token.startswith("cb_"):
        hashed = hash_api_token(raw_token)
        token_obj = db.scalar(
            select(ApiToken).where(ApiToken.token_hash == hashed, ApiToken.is_active.is_(True))
        )
        if not token_obj:
            return None
        token_obj.last_used_at = datetime.now(timezone.utc)
        db.commit()
        return db.get(User, token_obj.user_id)

    payload = decode_access_token(raw_token)
    if not payload or "sub" not in payload:
        return None
    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        return None
    return db.get(User, user_id)
