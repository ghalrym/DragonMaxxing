from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "The Cedarbrook Lantern"
    company_name: str = "Lantern Press & Wire Co."
    tagline: str = "Independent Valley Journalism — Printed in Ink, Streamed to Your AI."
    database_url: str = "postgresql+psycopg2://lantern:lantern@db:5432/cedarbrook_lantern"
    secret_key: str = "cedarbrook-lantern-1894-valley-press-secret-key"
    site_base_url: str = "http://localhost:8000"
    session_cookie_name: str = "cbl_session"
    session_max_age_seconds: int = 60 * 60 * 24 * 14  # 14 days
    seed_data_dir: str = str(BASE_DIR / "seed_data")
    media_upload_dir: str = str(BASE_DIR / "media" / "uploads")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg2://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return url


settings = Settings()
