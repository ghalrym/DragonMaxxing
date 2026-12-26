#!/usr/bin/env bash
set -euo pipefail

echo "[entrypoint] Running Alembic migrations..."
alembic upgrade head

echo "[entrypoint] Ensuring default admin account exists..."
python -m app.cli ensure-default-admin "${DEFAULT_ADMIN_USER:-admin}" "${DEFAULT_ADMIN_PASS:-admin}"

echo "[entrypoint] Seeding initial articles if database is empty..."
python -m app.cli seed

echo "[entrypoint] Starting application..."
exec "$@"
