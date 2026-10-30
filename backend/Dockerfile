# 1 image, 2 command: API (mặc định) và worker (ghi đè command trong compose).
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Cài dependency trước (cache layer): chỉ phụ thuộc pyproject.toml
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install . && pip uninstall -y banking-credit-investigation

COPY . .
RUN pip install --no-deps -e .

RUN useradd -m -u 10001 appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.run_api:app", "--host", "0.0.0.0", "--port", "8000"]
# worker: python -m app.run_worker
