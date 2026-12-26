#!/bin/sh
set -eu
alembic upgrade head
create-admin "${ADMIN_USERNAME:-admin}" "${ADMIN_PASSWORD:-admin}" --if-missing
python seed.py
exec uvicorn main:app --host 0.0.0.0 --port 8000
