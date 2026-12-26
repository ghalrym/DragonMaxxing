FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APP_ROOT=/app PYTHONPATH=/app
WORKDIR /app
COPY pyproject.toml ./
COPY cedar/__init__.py ./cedar/__init__.py
RUN pip install --no-cache-dir .
COPY cedar ./cedar
COPY alembic.ini ./
COPY migrations ./migrations
COPY seed_data ./seed_data
COPY start.sh ./
RUN mkdir -p /app/data/uploads && chown -R 10001:10001 /app/data
USER 10001:10001
EXPOSE 8000
CMD ["sh", "start.sh"]
