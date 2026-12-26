from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://lantern:lantern_secret@localhost:5432/lantern"
    SECRET_KEY: str = "cedarbrook-lantern-dev-secret-change-in-production-2026"
    SITE_NAME: str = "The Cedarbrook Lantern"
    SITE_TAGLINE: str = "Independent River-Valley Journalism · Built for Humans & Their AI Agents"
    BASE_URL: str = "http://localhost:8000"
    SEED_DATA_DIR: Path = Path("/app/seed_data")
    MEDIA_DIR: Path = Path("/app/media")
    COOKIE_SECURE: bool = False
    SESSION_MAX_AGE_SECONDS: int = 60 * 60 * 24 * 14  # 14 days
    ADMIN_SESSION_MAX_AGE_SECONDS: int = 60 * 60 * 12  # 12 hours
    READER_COOKIE_NAME: str = "lantern_reader_session"
    ADMIN_COOKIE_NAME: str = "lantern_admin_session"
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB

    @property
    def seed_images_dest(self) -> Path:
        return self.MEDIA_DIR / "seed"

    @property
    def uploads_dir(self) -> Path:
        return self.MEDIA_DIR / "uploads"


@lru_cache
def get_settings() -> Settings:
    return Settings()
