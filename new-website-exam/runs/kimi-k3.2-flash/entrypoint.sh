#!/usr/bin/env bash
set -euo pipefail

python - <<'PY'
import os, time
from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL", "postgresql+psycopg://postgres:postgres@db:5432/cedarbrook")
for attempt in range(60):
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("[entrypoint] database reachable")
        break
    except Exception as exc:
        print(f"[entrypoint] waiting for postgres ({attempt + 1}/60): {exc.__class__.__name__}")
        time.sleep(1)
else:
    raise SystemExit("Database did not become reachable in time")
PY

alembic upgrade head
create-admin "${ADMIN_USERNAME:-admin}" "${ADMIN_PASSWORD:-admin}"
python -m app.seed

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
