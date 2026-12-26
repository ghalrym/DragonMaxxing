import base64
import hashlib
import secrets
from datetime import datetime, timezone
from typing import Optional

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ApiToken, User


def _get_fernet() -> Fernet:
    digest = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt="cedarbrook-session-v1")


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_session_cookie_value(user_id: int) -> str:
    return _get_serializer().dumps({"uid": user_id})


def decode_session_cookie_value(cookie_val: str) -> Optional[int]:
    try:
        data = _get_serializer().loads(cookie_val, max_age=settings.session_max_age_seconds)
        uid = data.get("uid")
        return int(uid) if uid is not None else None
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None


def hash_api_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def encrypt_api_token(raw_token: str) -> str:
    return _get_fernet().encrypt(raw_token.encode("utf-8")).decode("utf-8")


def decrypt_api_token(encrypted_token: str) -> str:
    try:
        return _get_fernet().decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""


def issue_api_token(db: Session, user: User, name: str = "Default MCP & API Key") -> tuple[ApiToken, str]:
    role_tag = "adm" if user.is_admin else "usr"
    raw_secret = secrets.token_urlsafe(28)
    raw_token = f"cbl_{role_tag}_{raw_secret}"
    token_obj = ApiToken(
        user_id=user.id,
        name=name.strip() or "MCP Agent Key",
        token_prefix=f"{raw_token[:14]}...",
        token_hash=hash_api_token(raw_token),
        token_encrypted=encrypt_api_token(raw_token),
        is_active=True,
    )
    db.add(token_obj)
    db.commit()
    db.refresh(token_obj)
    return token_obj, raw_token


def resolve_user_from_token_or_basic(
    request: Request, db: Session
) -> tuple[Optional[User], Optional[ApiToken]]:
    """Resolve user via Bearer token, X-API-Key, ?token=/api_key= query param, or HTTP Basic Auth."""
    raw_token: Optional[str] = None

    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()
    elif auth_header.lower().startswith("basic "):
        b64_part = auth_header[6:].strip()
        try:
            decoded = base64.b64decode(b64_part).decode("utf-8")
            if ":" in decoded:
                username, password = decoded.split(":", 1)
                user = db.scalar(select(User).where(User.username == username))
                if user and verify_password(password, user.password_hash):
                    return user, None
        except Exception:
            pass

    if not raw_token:
        raw_token = (
            request.headers.get("X-API-Key")
            or request.query_params.get("token")
            or request.query_params.get("api_key")
        )
        if raw_token:
            raw_token = raw_token.strip()

    if raw_token:
        token_digest = hash_api_token(raw_token)
        api_token = db.scalar(
            select(ApiToken).where(ApiToken.token_hash == token_digest, ApiToken.is_active.is_(True))
        )
        if api_token:
            api_token.last_used_at = datetime.now(timezone.utc)
            db.commit()
            return api_token.user, api_token

    return None, None


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    """Resolve current user from session cookie OR API token / Basic Auth."""
    cookie_val = request.cookies.get(settings.session_cookie_name)
    if cookie_val:
        user_id = decode_session_cookie_value(cookie_val)
        if user_id is not None:
            user = db.get(User, user_id)
            if user is not None:
                return user

    user, _ = resolve_user_from_token_or_basic(request, db)
    return user


def require_authenticated_user(user: Optional[User] = Depends(get_optional_user)) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in or provide a Bearer API/MCP token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin_api_user(user: User = Depends(require_authenticated_user)) -> User:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return user
