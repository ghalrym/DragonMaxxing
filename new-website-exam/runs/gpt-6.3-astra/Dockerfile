FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app:${PATH}"
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chmod +x create-admin && useradd -M newspaper && mkdir -p media && chown newspaper media
USER newspaper
EXPOSE 8000
CMD ["sh", "-ec", "alembic upgrade head && python seed.py && exec uvicorn main:app --host 0.0.0.0 --port 8000"]
