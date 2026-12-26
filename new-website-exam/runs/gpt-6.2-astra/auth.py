import hashlib
import os
import re
import secrets
from datetime import timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError

from db import Credential, User, utcnow


COOKIE_NAME = "cedar_session"
SESSION_AGE = timedelta(days=14)


def normalize_name(username):
    name = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.@+\-]{0,127}", name):
        raise ValueError("Use letters, numbers, or an email address for your username.")
    return name


def hash_password(password):
    if not password or len(password) > 512:
        raise ValueError("Choose a password between 1 and 512 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return salt.hex() + "." + digest.hex()


def create_user(db, username, password):
    user = User(username=normalize_name(username), password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("That username is already in use.") from None
    return user


def authenticate(db, username, password):
    if len(password) > 512:
        return None
    user = db.scalar(select(User).where(User.username == username.strip().lower()))
    if user:
        salt, expected = user.password_hash.split(".")
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        if secrets.compare_digest(actual.hex(), expected):
            return user
    return None


def _digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def _issue(db, user, kind, expires_at=None):
    raw = secrets.token_urlsafe(36)
    db.add(Credential(digest=_digest(raw), user_id=user.id, kind=kind, expires_at=expires_at))
    db.commit()
    return raw


def login_user(response, db, user):
    raw = _issue(db, user, "session", utcnow() + SESSION_AGE)
    response.set_cookie(COOKIE_NAME, raw, httponly=True, samesite="lax",
                        secure=os.getenv("COOKIE_SECURE", "").lower() == "true",
                        max_age=int(SESSION_AGE.total_seconds()))


def _user_for(db, raw, kind):
    if raw and len(raw) <= 256:
        return db.scalar(select(User).join(Credential).where(
            Credential.digest == _digest(raw), Credential.kind == kind,
            or_(Credential.expires_at.is_(None), Credential.expires_at > utcnow())))


def get_bearer_user(request, db):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() == "bearer":
        return _user_for(db, token, "agent")


def get_current_user(request, db):
    if "authorization" in request.headers:
        return get_bearer_user(request, db)
    return _user_for(db, request.cookies.get(COOKIE_NAME), "session")


def logout_user(request, response, db):
    raw = request.cookies.get(COOKIE_NAME)
    if raw:
        db.execute(delete(Credential).where(Credential.kind == "session", Credential.digest == _digest(raw)))
        db.commit()
    response.delete_cookie(COOKIE_NAME)


def issue_token(db, user):
    return _issue(db, user, "agent")


def revoke_tokens(db, user):
    db.execute(delete(Credential).where(Credential.user_id == user.id, Credential.kind == "agent"))
    db.commit()
