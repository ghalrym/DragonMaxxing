from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "The Cedarbrook Dispatch"
    tagline: str = "Independent Valley Journalism · Human & Agent Ready"
    database_url: str = (
        "postgresql+psycopg://cedarbrook:cedarbrook_secret_password@db:5432/cedarbrook_news"
    )
    secret_key: str = "cedarbrook-dispatch-dev-secret-key"
    media_dir: Path = Path("/app/media")
    seed_data_dir: Path = Path("/app/seed_data")
    session_cookie_name: str = "cedarbrook_session"
    session_max_age: int = 60 * 60 * 24 * 14  # 14 days

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
