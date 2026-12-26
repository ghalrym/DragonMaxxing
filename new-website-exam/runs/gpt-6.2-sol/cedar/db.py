import os
import secrets
from pathlib import Path

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def database_url():
    return os.environ.get("DATABASE_URL") or URL.create(
        "postgresql+psycopg",
        username="cedar",
        password=os.environ.get("POSTGRES_PASSWORD", "cedar-local"),
        host="db",
        database="cedar",
    )


ROOT = Path(os.environ.get("APP_ROOT", Path(__file__).resolve().parent.parent))
DATA_PATH = Path(os.environ.get("DATA_PATH", ROOT / "data"))
UPLOAD_PATH = DATA_PATH / "uploads"
UPLOAD_PATH.mkdir(parents=True, exist_ok=True)

engine = create_engine(database_url(), pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with Session() as db:
        yield db


def session_secret():
    if secret := os.environ.get("SESSION_SECRET"):
        return secret
    path = DATA_PATH / "session-key"
    if not path.exists():
        temporary = DATA_PATH / f".session-key-{secrets.token_hex(8)}"
        try:
            file_descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(file_descriptor, "w") as key_file:
                key_file.write(secrets.token_urlsafe(48))
            try:
                path.hardlink_to(temporary)
            except FileExistsError:
                pass
        finally:
            temporary.unlink(missing_ok=True)
    return path.read_text()
