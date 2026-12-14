FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY data_engineering /app/data_engineering
COPY machine_learning /app/machine_learning
COPY knowledge_graph /app/knowledge_graph
COPY rag_engine /app/rag_engine
COPY database /app/database
COPY datasets/dataset_catalogue.json /app/datasets/dataset_catalogue.json

RUN mkdir -p /app/datasets/raw /app/datasets/uploads && chown -R appuser:appgroup /app

USER appuser
WORKDIR /app/backend
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
