# Hướng dẫn chạy dự án (Windows / PowerShell)

## Yêu cầu
- Python 3.11+, Docker Desktop (Compose v2.24+).
- GPU NVIDIA nếu muốn chạy vLLM local. Nếu không, dùng API OpenAI-compatible bên ngoài.

> Tất cả lệnh dưới đây chạy từ thư mục gốc `banking-credit-investigation`, không cần `make`.

## Cách A - Hạ tầng bằng Docker, app chạy local (khuyên dùng khi dev)
```powershell
# 1. Cấu hình
Copy-Item backend\.env.example backend\.env

# 2. Bật hạ tầng
docker compose -f deploy/docker-compose.yml up -d postgres redis minio langfuse-db langfuse

# 3. Cài backend (nên dùng venv)
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 4. Migrate + seed
alembic upgrade head
python ..\scripts\seed_reference_data.py

# 5. Chạy API
uvicorn app.run_api:app --reload --port 8000

# Terminal khác (đã kích hoạt venv): chạy worker
python -m app.run_worker
```
Kiểm tra: <http://localhost:8000/health>, <http://localhost:8000/ready>, <http://localhost:8000/docs>.

## Cách B - Toàn bộ stack bằng Docker
```powershell
Copy-Item backend\.env.example backend\.env

# hot reload + mock nguồn ngoài
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.dev.yml up -d --build
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.dev.yml exec api alembic upgrade head
```
Seed chạy từ máy host (DB đã publish cổng 5432, cần đã `pip install -e backend`):
```powershell
python scripts\seed_reference_data.py
```

Truy cập qua gateway: <http://localhost> (Nginx) → `/api/...`.

## Chạy kèm LLM local (GPU)
```powershell
docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.dev.yml --profile gpu up -d --build
```
Trong `backend/.env`: `LLM_BASE_URL=http://localhost:8001/v1`, `EMBEDDING_BASE_URL=http://localhost:8002/v1`.
Không có GPU: đặt `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` trỏ tới dịch vụ ngoài.

## Cổng dịch vụ
| Dịch vụ | URL / cổng |
|---|---|
| API | 8000 |
| Nginx | 80 |
| PostgreSQL chính | 5432 |
| PostgreSQL Langfuse | 5433 |
| Langfuse UI | http://localhost:3001 |
| MinIO API / Console | 9000 / http://localhost:9001 (minioadmin/minioadmin) |
| Redis | 6379 |
| vLLM LLM / Embedding | 8001 / 8002 |

## Langfuse
1. Mở <http://localhost:3001>, tạo tài khoản + project.
2. Tạo API keys, điền `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` trong `backend/.env`.
3. Khi chưa có key, telemetry tự tắt.

## Lệnh thường dùng (chạy trong `backend`, đã kích hoạt venv)
| Việc | Lệnh |
|---|---|
| Migrate | `alembic upgrade head` |
| Tạo migration | `alembic revision --autogenerate -m "mô tả"` |
| Lùi 1 migration | `alembic downgrade -1` |
| Chạy test | `pytest` / `pytest tests/unit` |
| Lint / format | `ruff check .` / `ruff format .` |
| Xem log service | `docker compose -f deploy/docker-compose.yml logs -f api` |
| Dừng | `docker compose -f deploy/docker-compose.yml down` |
| Dừng + xoá volume | `docker compose -f deploy/docker-compose.yml down -v` |
| Vào psql | `docker compose -f deploy/docker-compose.yml exec postgres psql -U postgres -d credit_investigation` |

## Chuyển sang nguồn ngoài thật
Đặt `EXTERNAL_USE_MOCK=false` và điền `*_BASE_URL`, `*_API_KEY` của DMS/CIC/T24/LOS; implement `client.py` tương ứng.

## Sự cố thường gặp
- **`extension "vector" does not exist`**: dùng image `pgvector/pgvector`, không phải `postgres` thường.
- **Migration 0001 lỗi "already exists"**: DB đã có schema (ví dụ nạp `schema.sql` thủ công) → `docker compose ... down -v` rồi chạy lại, hoặc `alembic stamp 0001`.
- **SSE bị đệm**: gọi qua Nginx (đã tắt `proxy_buffering`) hoặc trực tiếp cổng 8000.
- **`env_file` báo thiếu**: chạy `Copy-Item backend\.env.example backend\.env`.
