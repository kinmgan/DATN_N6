# Multi-target Dockerfile:
#   - target `api`    : nhẹ, không chứa PyTorch/OpenCV (dùng cho API & migrate)
#   - target `worker` : cài thêm extra `.[ocr]` + system libs cho RapidOCR/VietOCR/OpenCV
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# ---------------- Target: API & Migrate ----------------
FROM base AS api

COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install . && pip uninstall -y banking-credit-investigation

COPY . .
RUN pip install --no-deps -e . \
    && mkdir -p /app/.ocr_cache \
    && useradd -m -u 10001 appuser && chown -R appuser /app

USER appuser

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.run_api:app", "--host", "0.0.0.0", "--port", "8000"]

# ---------------- Target: OCR / Background Worker ----------------
FROM base AS worker

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install ".[ocr]" && pip uninstall -y banking-credit-investigation
# vietocr 0.3.13 -> gdown 4.4.0 cần pkg_resources (đã bị gỡ ở setuptools>=82)
RUN pip install "setuptools<81"

COPY . .
RUN pip install --no-deps -e . \
    && mkdir -p /app/.ocr_cache \
    && useradd -m -u 10001 appuser && chown -R appuser /app

USER appuser

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import os, redis; r = redis.from_url(os.environ['REDIS_URL']); r.ping()" || exit 1

CMD ["python", "-m", "app.run_worker"]
