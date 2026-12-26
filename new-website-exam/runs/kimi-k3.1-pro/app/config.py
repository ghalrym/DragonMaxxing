import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@db:5432/cedarbrook_signal",
)
SECRET_KEY = os.getenv("SECRET_KEY", "cedarbrook-local-development-secret")
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", BASE_DIR / "media"))
SEED_DIR = Path(os.getenv("SEED_DIR", BASE_DIR / "seed_data"))
SITE_NAME = "The Cedarbrook Signal"
SITE_URL = os.getenv("SITE_URL", "http://localhost:8000")
MCP_ENDPOINT = os.getenv("MCP_ENDPOINT", f"{SITE_URL}/mcp")
