from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "The Cedarbrook Lantern"
    APP_TAGLINE: str = "Independent Valley Journalism · Human-Read, Agent-Ready"
    DATABASE_URL: str = (
        "postgresql+psycopg://lantern:lantern_secret@db:5432/cedarbrook_lantern"
    )
    SECRET_KEY: str = "cedarbrook-lantern-editorial-secret-key-change-in-production-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 14  # 14 days
    SESSION_COOKIE_NAME: str = "lantern_session"
    SEED_DATA_DIR: Path = Path("/app/seed_data")
    UPLOADS_DIR: Path = Path("/app/uploads")
    SITE_URL: str = "http://localhost:8000"


settings = Settings()
