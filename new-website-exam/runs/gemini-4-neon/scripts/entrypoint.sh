#!/usr/bin/env bash
set -euo pipefail

echo "[Cedarbrook Lantern] Waiting for PostgreSQL..."
python - <<'PY'
import os, time, psycopg

url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
for attempt in range(30):
    try:
        with psycopg.connect(url) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        print("[Cedarbrook Lantern] PostgreSQL is ready.")
        break
    except Exception as exc:
        if attempt == 29:
            raise
        time.sleep(1)
PY

echo "[Cedarbrook Lantern] Running Alembic migrations..."
alembic upgrade head

echo "[Cedarbrook Lantern] Ensuring default admin account exists..."
create-admin "${DEFAULT_ADMIN_USER:-admin}" "${DEFAULT_ADMIN_PASS:-admin}" --if-not-exists

echo "[Cedarbrook Lantern] Seeding newsroom articles from seed_data..."
seed-lantern

echo "[Cedarbrook Lantern] Launching web server..."
exec "$@"
