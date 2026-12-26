from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/cedarbrook"
    secret_key: str = "cedarbrook-signal-dev-secret-change-me"
    admin_username: str = "admin"
    admin_password: str = "admin"
    public_base_url: str = "http://localhost:8000"
    media_dir: str = "media"
    seed_dir: str = "seed_data"
    session_https_only: bool = False


settings = Settings()
BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_PATH = Path(settings.media_dir)
if not MEDIA_PATH.is_absolute():
    MEDIA_PATH = BASE_DIR / MEDIA_PATH
MEDIA_PATH.mkdir(parents=True, exist_ok=True)
