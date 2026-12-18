FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    GASTOS_DB_PATH=/data/gastos.db

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app

# O banco SQLite fica em /data: monte um volume persistente nesse caminho.
RUN mkdir -p /data
VOLUME ["/data"]

EXPOSE 8000
# $PORT é definido por muitas hospedagens; padrão 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
