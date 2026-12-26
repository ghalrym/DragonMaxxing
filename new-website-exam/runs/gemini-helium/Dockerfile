FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY pyproject.toml .
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY seed_data ./seed_data
COPY entrypoint.sh /entrypoint.sh

RUN pip install --no-deps -e . \
    && chmod +x /entrypoint.sh \
    && mkdir -p /app/media/seed /app/media/uploads

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
