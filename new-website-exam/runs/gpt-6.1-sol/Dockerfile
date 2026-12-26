FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENV PATH="/app:${PATH}"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chmod +x start.sh create-admin && mkdir -p uploads && useradd --uid 10001 --create-home cedar && chown -R cedar:cedar /app
USER cedar
EXPOSE 8000
CMD ["./start.sh"]
