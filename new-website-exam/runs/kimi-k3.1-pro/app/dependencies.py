from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .database import get_db
from .models import AccessToken, User
from .security import hash_access_token


def bearer_user(request: Request, db: Session) -> User | None:
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None
    token_hash = hash_access_token(authorization.removeprefix("Bearer ").strip())
    token = db.query(AccessToken).filter(AccessToken.token_hash == token_hash).first()
    if not token or not token.user.is_active:
        return None
    token.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return token.user


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    agent_user = bearer_user(request, db)
    if agent_user:
        return agent_user
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    user = db.get(User, user_id)
    return user if user and user.is_active else None


def current_user(user: User | None = Depends(optional_user)) -> User:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in or provide a bearer token")
    return user


def current_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user
