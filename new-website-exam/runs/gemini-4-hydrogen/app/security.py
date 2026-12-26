import secrets
import bcrypt
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def generate_mcp_token(is_admin: bool = False) -> str:
    """Generate a high-entropy bearer token for MCP and REST API usage."""
    prefix = "cd_adm_" if is_admin else "cd_usr_"
    return f"{prefix}{secrets.token_urlsafe(32)}"


def _get_serializer() -> URLSafeTimedSerializer:
    settings = get_settings()
    return URLSafeTimedSerializer(settings.secret_key, salt="cedarbrook-session")


def create_session_token(user_id: int) -> str:
    """Create a signed session token for web cookies."""
    return _get_serializer().dumps({"uid": user_id})


def decode_session_token(token: str) -> int | None:
    """Decode and validate a signed session cookie token."""
    settings = get_settings()
    try:
        data = _get_serializer().loads(token, max_age=settings.session_max_age)
        uid = data.get("uid")
        return int(uid) if uid is not None else None
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None


def extract_bearer_token(request: Request) -> str | None:
    """Extract Bearer token from Authorization header, X-API-Key header, or token query param."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    api_key = request.headers.get("X-API-Key")
    if api_key and api_key.strip():
        return api_key.strip()
    query_token = request.query_params.get("token")
    if query_token and query_token.strip():
        return query_token.strip()
    return None


def resolve_user_from_request(request: Request, db: Session) -> User | None:
    """Resolve authenticated User from Bearer/API token or session cookie."""
    token = extract_bearer_token(request)
    if token:
        user = db.scalar(
            select(User).where(User.mcp_token == token, User.is_active.is_(True))
        )
        if user:
            return user

    settings = get_settings()
    cookie_val = request.cookies.get(settings.session_cookie_name)
    if cookie_val:
        uid = decode_session_token(cookie_val)
        if uid is not None:
            user = db.scalar(select(User).where(User.id == uid, User.is_active.is_(True)))
            if user:
                return user
    return None


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    """Return current authenticated user or None if anonymous."""
    return resolve_user_from_request(request, db)


def get_current_user(
    user: User | None = Depends(get_optional_user),
) -> User:
    """Require an authenticated user (reader or admin)."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign up for a free account or provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_admin(
    user: User | None = Depends(get_optional_user),
) -> User:
    """Require the authenticated admin user."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return user
