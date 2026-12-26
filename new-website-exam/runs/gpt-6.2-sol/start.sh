#!/bin/sh
set -eu
alembic upgrade head
python -m cedar.cli
exec uvicorn cedar.main:app --host 0.0.0.0 --port 8000 --proxy-headers
