#!/bin/sh
set -eu
alembic upgrade head
python -m app.cli create-admin admin admin
python -m app.cli seed
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
