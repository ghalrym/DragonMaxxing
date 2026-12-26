import hashlib
import os
import re
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    create_engine,
    delete,
    event,
    func,
    or_,
    select,
    text,
)
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

url = make_url(
    os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://post:cedarbrook@db:5432/newspaper"
    )
)
if url.drivername == "postgresql":
    url = url.set(drivername="postgresql+psycopg")
engine = create_engine(url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

if url.get_backend_name() == "sqlite":

    @event.listens_for(engine, "connect")
    def sqlite_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


def get_db():
    with SessionLocal() as db:
        yield db


def utcnow():
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(Text)
    is_admin: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (
        Index("uq_username", func.lower(username), unique=True),
        Index(
            "uq_admin",
            is_admin,
            unique=True,
            postgresql_where=text("is_admin"),
            sqlite_where=text("is_admin"),
        ),
    )


class Token(Base):
    __tablename__ = "tokens"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(7))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("kind IN ('api', 'session')"),)


class Article(Base):
    __tablename__ = "articles"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text, index=True)
    author: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default="")
    premium: Mapped[bool] = mapped_column(default=False)
    image_url: Mapped[str] = mapped_column(Text, default="")
    image_alt: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Bookmark(Base):
    __tablename__ = "bookmarks"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True
    )
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SeedBatch(Base):
    """A receipt so removed or edited stories stay that way across restarts."""

    __tablename__ = "seed_batches"
    name: Mapped[str] = mapped_column(Text, primary_key=True)


hasher = PasswordHasher()


def check_credentials(username, password, *, admin=False):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._+@-]{2,63}", username):
        raise ValueError(
            "Choose a 3–64 character username starting with a letter or number. Only letters, numbers and . _ + @ - are allowed."
        )
    minimum = 1 if admin else 8
    if not minimum <= len(password) <= 256:
        raise ValueError(f"Use a password between {minimum} and 256 characters.")


def save_user(db, user):
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("That username is taken.") from exc
    return user


def create_user(db, username, password):
    username = username.strip()
    check_credentials(username, password)
    return save_user(db, User(username=username, password_hash=hasher.hash(password)))


def matches(user, password):
    try:
        return hasher.verify(user.password_hash, password)
    except VerifyMismatchError:
        return False


def authenticate(db, username, password):
    username = username.strip()
    try:
        check_credentials(username, password, admin=True)
    except ValueError:
        return None
    user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if user and matches(user, password):
        return user
    return None


def set_admin(db, username, password, *, bootstrap=False):
    username = username.strip()
    check_credentials(username, password, admin=True)
    admin = db.scalar(select(User).where(User.is_admin).with_for_update())
    if admin:
        if bootstrap:
            return admin
        initial = admin.username == "admin" and matches(admin, "admin")
        if username.lower() != admin.username.lower() and not initial:
            raise ValueError(
                "An administrator already exists. Use the same username to reset the password."
            )
        db.execute(delete(Token).where(Token.user_id == admin.id))
    else:
        admin = User(is_admin=True)
    admin.username = username
    admin.password_hash = hasher.hash(password)
    return save_user(db, admin)


def token_digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue_token(db, user, kind):
    if kind not in ("api", "session"):
        raise ValueError("Unknown token type")
    value = secrets.token_urlsafe(32)
    deadline = utcnow() + timedelta(days=30) if kind == "session" else None
    db.add(
        Token(
            digest=token_digest(value), kind=kind, user_id=user.id, expires_at=deadline
        )
    )
    db.commit()
    return value


def resolve_token(db, token, kind):
    if not token:
        return None
    return db.scalar(
        select(User)
        .join(Token)
        .where(
            Token.digest == token_digest(token),
            Token.kind == kind,
            or_(Token.expires_at.is_(None), Token.expires_at > utcnow()),
        )
    )


def revoke_token(db, token):
    if token:
        db.execute(delete(Token).where(Token.digest == token_digest(token)))
        db.commit()


def revoke_all(db, user, kind):
    db.execute(delete(Token).where(Token.user_id == user.id, Token.kind == kind))
    db.commit()
