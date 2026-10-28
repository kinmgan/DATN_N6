# Banking Credit Investigation

Trợ lý AI hỗ trợ **thẩm định tín dụng doanh nghiệp**: đối chiếu hồ sơ vay (DMS), core banking (T24), CIC và kho tri thức pháp lý, mọi kết luận đều có **bằng chứng + trích dẫn**.

> Repo này là **khung hạ tầng** (infrastructure skeleton). Phần logic nghiệp vụ (services, controllers, DTO, agent, tools, tasks) để trống và đánh dấu `TODO` / `NotImplementedError`.

## Nguyên tắc bất biến
- Hỗ trợ, không thay thế quyết định của con người.
- Fact-grounded: không có căn cứ => `INSUFFICIENT_EVIDENCE`.
- Read-only với LOS / DMS / T24 / CIC.
- Cách ly dữ liệu theo Workspace (403 nếu CLOSED / chưa được gán).
- Audit fail-closed, bảng `external_query_records` append-only.

Chi tiết: [`../context.md`](../context.md).

## Tech stack
FastAPI (async) · SQLAlchemy 2 + asyncpg · PostgreSQL 16 + pgvector · Alembic · Redis + ARQ · MinIO · vLLM (OpenAI-compatible) · Langfuse · Nginx · Docker Compose.

## Cấu trúc
```
backend/    FastAPI + ARQ worker (app/, alembic/, tests/)
frontend/   React + TypeScript (chưa khởi tạo)
deploy/     docker-compose, nginx
seed/       dữ liệu mô phỏng CIC/T24/LOS/DMS, văn bản luật
scripts/    script tiện ích (seed_reference_data.py ...)
evals/      bộ câu hỏi đánh giá agent
docs/       ARCHITECTURE.md, RUNNING.md, ADR
```

## Bắt đầu nhanh
```powershell
Copy-Item backend\.env.example backend\.env
docker compose -f deploy/docker-compose.yml up -d postgres redis minio langfuse-db langfuse
cd backend
pip install -e ".[dev]"
alembic upgrade head                       # tạo schema + trigger audit
python ..\scripts\seed_reference_data.py   # nạp external_source_systems
uvicorn app.run_api:app --reload --port 8000   # http://localhost:8000/docs
python -m app.run_worker                   # terminal khác
```
Hướng dẫn đầy đủ: [docs/RUNNING.md](docs/RUNNING.md) · Kiến trúc: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Những gì đã có sẵn / cần bạn làm
| Đã sẵn sàng | Bạn implement |
|---|---|
| Docker/Compose, Nginx (SSE) | Services, controllers, DTO của 8 module |
| Config, logging (request id), exceptions | `api/deps.py`: `get_current_user`, `require_role`, `require_workspace_access` |
| Engine/session, Redis, MinIO, LLM, Langfuse client | Agent loop/prompts/tools, scope check |
| Models 1-1 với `schema.sql` + 2 migration | OCR / chunker / embedder |
| External base client (timeout, retry, circuit breaker, read-only) | Client thật + mock của CIC/T24/DMS/LOS |
| `BaseRepository` generic CRUD | Repository nghiệp vụ, hybrid search |
| ARQ worker settings | Nội dung các task |
