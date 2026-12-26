import hashlib
import hmac
import secrets
from datetime import datetime, timezone

import bcrypt
from fastapi import Request, Response
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ApiToken, User

settings = get_settings()

_reader_serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt="lantern-reader-v1")
_admin_serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt="lantern-admin-v1")


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_api_token(db: Session, user: User, name: str, scope: str) -> tuple[ApiToken, str]:
    prefix_tag = "ctl_a_" if scope == "admin" else "ctl_u_"
    raw_token = f"{prefix_tag}{secrets.token_urlsafe(32)}"
    token_prefix = raw_token[:14] + "..."
    token_obj = ApiToken(
        user_id=user.id,
        name=name.strip() or "AI Agent Token",
        scope=scope,
        token_prefix=token_prefix,
        token_hash=hash_token(raw_token),
    )
    db.add(token_obj)
    db.commit()
    db.refresh(token_obj)
    return token_obj, raw_token


def set_reader_session(response: Response, user_id: int) -> None:
    value = _reader_serializer.dumps({"uid": user_id})
    response.set_cookie(
        key=settings.READER_COOKIE_NAME,
        value=value,
        max_age=settings.SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        path="/",
    )


def clear_reader_session(response: Response) -> None:
    response.delete_cookie(key=settings.READER_COOKIE_NAME, path="/")


def set_admin_session(response: Response, user_id: int) -> None:
    value = _admin_serializer.dumps({"uid": user_id, "role": "admin"})
    response.set_cookie(
        key=settings.ADMIN_COOKIE_NAME,
        value=value,
        max_age=settings.ADMIN_SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        path="/",
    )


def clear_admin_session(response: Response) -> None:
    response.delete_cookie(key=settings.ADMIN_COOKIE_NAME, path="/")


def _extract_bearer(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if not auth:
        return None
    parts = auth.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        token = parts[1].strip()
        return token or None
    return None


def resolve_bearer_token(db: Session, raw_token: str) -> tuple[User, ApiToken] | None:
    digest = hash_token(raw_token)
    stmt = (
        select(ApiToken)
        .where(ApiToken.token_hash == digest, ApiToken.revoked_at.is_(None))
    )
    token_obj = db.scalar(stmt)
    if not token_obj:
        return None
    # Constant-time confirmation of hash
    if not hmac.compare_digest(token_obj.token_hash, digest):
        return None
    user = db.get(User, token_obj.user_id)
    if not user or not user.is_active:
        return None
    token_obj.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return user, token_obj


def get_session_user_from_cookie(
    request: Request, db: Session, cookie_name: str, serializer: URLSafeTimedSerializer, max_age: int
) -> User | None:
    raw = request.cookies.get(cookie_name)
    if not raw:
        return None
    try:
        data = serializer.loads(raw, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    uid = data.get("uid")
    if not isinstance(uid, int):
        return None
    user = db.get(User, uid)
    if not user or not user.is_active:
        return None
    return user


def get_current_admin(request: Request, db: Session) -> User | None:
    # Check admin session cookie strictly
    user = get_session_user_from_cookie(
        request,
        db,
        settings.ADMIN_COOKIE_NAME,
        _admin_serializer,
        settings.ADMIN_SESSION_MAX_AGE_SECONDS,
    )
    if user and user.is_admin:
        return user
    return None


def get_current_admin_api(request: Request, db: Session) -> tuple[User, ApiToken | None] | None:
    bearer = _extract_bearer(request)
    if bearer:
        resolved = resolve_bearer_token(db, bearer)
        if resolved:
            user, tok = resolved
            if user.is_admin and tok.scope == "admin":
                return user, tok
        return None
    admin_user = get_current_admin(request, db)
    if admin_user:
        return admin_user, None
    return None


def get_current_reader(request: Request, db: Session) -> User | None:
    # 1. Explicit reader session cookie
    reader = get_session_user_from_cookie(
        request,
        db,
        settings.READER_COOKIE_NAME,
        _reader_serializer,
        settings.SESSION_MAX_AGE_SECONDS,
    )
    if reader:
        return reader
    # 2. If logged into admin desk, also allow viewing premium articles seamlessly
    admin = get_current_admin(request, db)
    if admin:
        return admin
    return None


def get_current_api_user(request: Request, db: Session) -> tuple[User, ApiToken | None] | None:
    bearer = _extract_bearer(request)
    if bearer:
        resolved = resolve_bearer_token(db, bearer)
        if resolved:
            return resolved
        return None
    reader = get_current_reader(request, db)
    if reader:
        return reader, None
    return None


def get_bearer_auth(request: Request, db: Session) -> tuple[User, ApiToken] | None:
    bearer = _extract_bearer(request)
    if not bearer:
        return None
    return resolve_bearer_token(db, bearer)
