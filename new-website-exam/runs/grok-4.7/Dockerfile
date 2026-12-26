FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x /app/create-admin /app/scripts/start.sh \
    && ln -sf /app/create-admin /usr/local/bin/create-admin \
    && mkdir -p /app/uploads

EXPOSE 8000

CMD ["/app/scripts/start.sh"]
