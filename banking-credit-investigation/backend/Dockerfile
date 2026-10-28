FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY . .
RUN pip install -e ".[dev]"

EXPOSE 8000

# 1 image, 2 command (override trong docker-compose):
#   API    : uvicorn app.run_api:app --host 0.0.0.0 --port 8000
#   Worker : python -m app.run_worker
CMD ["uvicorn", "app.run_api:app", "--host", "0.0.0.0", "--port", "8000"]
