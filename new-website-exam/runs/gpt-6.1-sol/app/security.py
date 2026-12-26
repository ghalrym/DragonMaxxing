import base64
import hashlib
import hmac
import secrets
from datetime import timedelta, timezone
from fastapi import HTTPException, Request
from sqlalchemy import select
from .models import Credential, User, now


def password_hash(password):
    salt = secrets.token_bytes(16)
    value = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return base64.b64encode(salt + value).decode()


def check_password(password, encoded):
    try:
        raw = base64.b64decode(encoded)
        return hmac.compare_digest(raw[16:], hashlib.scrypt(password.encode(), salt=raw[:16], n=16384, r=8, p=1))
    except (ValueError, TypeError):
        return False


def issue_key(db, user, kind='agent', label='Agent key'):
    token = 'cedar_' + secrets.token_urlsafe(36)
    db.add(Credential(user_id=user.id, digest=hashlib.sha256(token.encode()).hexdigest(), kind=kind, label=label, expires_at=now() + timedelta(days=14) if kind == 'session' else None))
    db.commit()
    return token


def current_user(request, db):
    header = request.headers.get('authorization', '')
    token = header[7:] if header.lower().startswith('bearer ') else request.session.get('token')
    if not token:
        return None
    cred = db.scalar(select(Credential).where(Credential.digest == hashlib.sha256(token.encode()).hexdigest()))
    if not cred or (cred.expires_at and cred.expires_at.replace(tzinfo=timezone.utc) < now()):
        return None
    return db.get(User, cred.user_id)


def require_user(request, db, admin=False):
    user = current_user(request, db)
    if not user:
        raise HTTPException(401, 'Sign in to continue.')
    if admin and not user.is_admin:
        raise HTTPException(403, 'Administrator access required.')
    return user


def csrf(request, token):
    expected = request.session.get('csrf', '')
    if not expected or not hmac.compare_digest(expected, token or ''):
        raise HTTPException(403, 'Your form expired. Refresh the page and try again.')


def api_csrf(request):
    if not request.headers.get('authorization', '').lower().startswith('bearer '):
        csrf(request, request.headers.get('x-csrf-token'))
