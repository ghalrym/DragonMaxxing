FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini entrypoint.sh create-admin ./
COPY alembic ./alembic
COPY app ./app
COPY seed_data ./seed_data

RUN chmod +x /app/entrypoint.sh /app/create-admin \
    && cp /app/create-admin /usr/local/bin/create-admin \
    && chmod +x /usr/local/bin/create-admin \
    && mkdir -p /app/media

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
