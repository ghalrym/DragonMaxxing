#!/bin/sh
set -e

echo "==> Running Alembic migrations..."
alembic upgrade head

echo "==> Ensuring single admin account is configured..."
create-admin "${ADMIN_USERNAME:-admin}" "${ADMIN_PASSWORD:-admin}"

echo "==> Seeding initial Cedarbrook Lantern articles (idempotent)..."
python -m app.seed

echo "==> Starting The Cedarbrook Lantern on 0.0.0.0:8000..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
