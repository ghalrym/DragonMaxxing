from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://lantern:lantern@localhost:5432/lantern"
    secret_key: str = "cedarbrook-lantern-dev-secret"
    upload_dir: str = "uploads"
    seed_dir: str = "seed_data"
    site_name: str = "The Cedarbrook Lantern"


settings = Settings()
