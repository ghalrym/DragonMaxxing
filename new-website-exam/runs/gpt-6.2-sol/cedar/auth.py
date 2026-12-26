import hashlib
import re
import secrets

from fastapi import HTTPException, Request
from pwdlib import PasswordHash
from sqlalchemy import select

from cedar.models import AccessKey, Account


passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash(secrets.token_urlsafe(32))


def account_name(value):
    return value.strip().lower()


def valid_username(value):
    return re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,39}", value) is not None


def authenticate(db, username, password):
    if len(password) > 128:
        return None
    account = db.scalar(select(Account).where(Account.username == account_name(username)))
    verified = passwords.verify(password, account.password_hash if account else DUMMY_HASH)
    return account if verified else None


def browser_account(db, request):
    account_id = request.session.get("account_id")
    return db.get(Account, account_id) if account_id is not None else None


def token_digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def issue_key(db, account, label):
    key = f"cedar_{secrets.token_urlsafe(32)}"
    db.add(AccessKey(account_id=account.id, label=label, prefix=key[:14], digest=token_digest(key)))
    db.commit()
    return key


def bearer_account(db, authorization):
    scheme, _, key = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not key.startswith("cedar_") or len(key) > 100:
        return None
    return db.scalar(
        select(Account).join(AccessKey).where(AccessKey.digest == token_digest(key))
    )


def request_account(db, request: Request, *, require_bearer=False):
    authorization = request.headers.get("authorization")
    if authorization is not None or require_bearer:
        account = bearer_account(db, authorization)
        if account is None:
            raise HTTPException(401, "Provide a valid Cedar Post access key.",
                                headers={"WWW-Authenticate": "Bearer"})
        return account
    return browser_account(db, request)


def csrf_token(request):
    if "csrf" not in request.session:
        request.session["csrf"] = secrets.token_urlsafe(32)
    return request.session["csrf"]


def check_csrf(request, submitted):
    expected = request.session.get("csrf")
    if not expected or not secrets.compare_digest(expected.encode(), submitted.encode()):
        raise HTTPException(403, "This form expired. Reload the page and try again.")
