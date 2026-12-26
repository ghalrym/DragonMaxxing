from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .models import AccessToken, User
from .schemas import UserCreate
from .security import create_access_token, hash_password, verify_password


def create_user(db: Session, data: UserCreate) -> User:
    username = data.username.lower()
    email = str(data.email).lower()
    existing = db.query(User).filter(or_(func.lower(User.username) == username, func.lower(User.email) == email)).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with that username or email already exists")
    user = User(username=username, email=email, password_hash=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.query(User).filter(or_(func.lower(User.username) == username.lower(), func.lower(User.email) == username.lower())).first()
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        return None
    return user


def issue_token(db: Session, user: User, label: str = "My news agent") -> tuple[str, AccessToken]:
    raw, token_hash, prefix = create_access_token()
    token = AccessToken(user=user, token_hash=token_hash, prefix=prefix, label=label[:100])
    db.add(token)
    db.commit()
    db.refresh(token)
    return raw, token
