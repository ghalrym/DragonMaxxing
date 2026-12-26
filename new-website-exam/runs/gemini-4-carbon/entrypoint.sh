#!/usr/bin/env bash
set -euo pipefail

echo "============================================================"
echo "  THE CEDARBROOK LANTERN — Starting Valley Newsroom & MCP   "
echo "============================================================"

echo "[1/4] Waiting for PostgreSQL database..."
python - <<'PY'
import sys, time
from sqlalchemy import create_engine, text
from app.config import settings

engine = create_engine(settings.sqlalchemy_database_url)
for attempt in range(30):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("PostgreSQL connection verified.")
        sys.exit(0)
    except Exception as exc:
        print(f"Waiting for PostgreSQL ({attempt + 1}/30): {exc}")
        time.sleep(1)
sys.exit(1)
PY

echo "[2/4] Running Alembic migrations..."
alembic upgrade head

echo "[3/4] Seeding Cedarbrook newsroom archive from ./seed_data..."
python -m app.seed

echo "[4/4] Ensuring single default admin account (admin / admin) via create-admin CLI..."
create-admin admin admin --if-not-exists

echo "============================================================"
echo "  Cedarbrook Lantern is live on http://0.0.0.0:8000         "
echo "============================================================"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
