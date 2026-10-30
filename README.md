# Banking Credit Investigation — khung dự án (N6)

Khung hạ tầng để bạn chỉ cần viết **logic nghiệp vụ**. Hạ tầng (DB, Redis, MinIO, LLM, Langfuse, nguồn ngoài, worker,
Docker, migration, model) đã nối sẵn và đã chạy thử trên Postgres + pgvector thật.

## Chạy nhanh

```bash
make env            # tạo backend/.env từ .env.example
make up-dev         # bật toàn bộ hạ tầng + api + worker (hot reload, nguồn ngoài mock)
make install        # cài deps Python (>=3.12) trên máy, để chạy được script seed/migrate (hạ tầng vẫn ở docker)
make seed-demo      # nguồn ngoài + admin/analyst + hồ sơ/workspace mẫu (make seed: chỉ phần nền)
```

`up-dev` đã tự chạy migration (service `migrate`) và mở cổng Postgres 5432 ra máy để script seed kết nối.

- API docs: http://localhost:8000/docs · Gateway: http://localhost · MinIO console: http://localhost:9001 · Langfuse: http://localhost:3000
- Tài khoản dev: `admin / admin123`, `analyst / analyst123` (**chỉ dev**).
- Không có GPU: không bật profile `gpu`; trỏ `LLM_BASE_URL_DOCKER` / `EMBEDDING_BASE_URL_DOCKER` (trong `backend/.env`) tới endpoint OpenAI-compatible bạn có. Có GPU: `make up-gpu`.

Chạy code trên máy, hạ tầng trong docker: `make infra && make install && make migrate && make seed && make run-api` (terminal khác: `make run-worker`).
`make help` liệt kê mọi lệnh. Test: `make test-unit` (không cần DB) · `TEST_DATABASE_URL=postgresql+asyncpg://… make test` (DB riêng, **bị xoá sạch schema**).

## Cấu trúc

```
backend/app/
  core/             config, security (JWT/bcrypt), exceptions + handler, logging (request id), enums (khớp schema.sql)
  api/              router.py (gom module), deps.py (auth/role/workspace), health.py (/health, /ready), sse.py
  infrastructure/   database, redis, base_repository, llm_gateway, storage (MinIO), observability (Langfuse),
                    document_processing (ocr/chunker/embedder), external/ (dms|cic|t24|los: client + mock_client)
  modules/<m>/      controllers · dtos · services · repositories · models   (m = identity, credit, workspace,
                    knowledge, external_query, conversation, audit, investigation[+agent,+tools])
  workers/          arq_worker.py + tasks/ (ingest_document, sync_los, sync_dms)
backend/alembic/    0001 = đúng schema.sql · 0002 = trigger
deploy/             docker-compose(.dev).yml, nginx/nginx.conf (tắt buffering cho SSE)
seed/  scripts/  evals/  docs/ (schema.sql, tài liệu N6, sơ đồ kiến trúc)
```

## Đã làm sẵn / để bạn làm

| Đã sẵn sàng (dùng ngay) | Để bạn làm (đánh dấu `TODO(ban)` trong code) |
|---|---|
| 20 model ↔ `schema.sql` 1-1 (kiểm bằng test + `alembic check`) | Logic UC-01…UC-10 trong `services/` và `controllers/` |
| Login JWT, `get_current_user`, `require_role`, `require_workspace_access` (NFR-002) | Agent: `investigation/agent/*`, các tool cụ thể (khung + `BaseTool` có sẵn) |
| Lưu tệp + dedupe SHA-256 → OCR → chunk → embed → `document_chunks`; tìm vector cosine (`KnowledgeService.search`) | Engine OCR cho PDF scan/ảnh (hiện: PDF có text layer + text/plain) |
| Nguồn ngoài chỉ-đọc: timeout/retry/circuit breaker, mock đọc từ `seed/` | Chỉnh path/field của client thật (`*/client.py`) theo API thực |
| `ExternalQueryService.record_query` ghi nhật ký append-only | Luồng tra cứu UC-05 (gọi gateway → `record_query`) |
| SSE endpoint nối dây (`/workspaces/{id}/threads/{id}/ask`) + vòng đời `investigation_runs` | Tạo `interaction_turns`, lưu evidence/citation |
| `/health`, `/ready`, logging có request id, Langfuse no-op khi tắt | `sync_los`, `sync_dms` (task rỗng) |

## Quy ước quan trọng

1. **`schema.sql` là nguồn chuẩn.** Migration 0001 chạy đúng file đó. Đổi schema = viết migration mới (`make migration m="..."`), sửa model tương ứng, rồi `make db-check` phải báo không còn khác biệt.
2. **Transaction:** `get_session()` commit khi handler thành công, rollback khi lỗi. Service **không commit**, chỉ `flush`. Luồng dài (SSE/agent, worker) dùng `session_scope()` cho các transaction ngắn.
3. **Module chỉ gọi nhau qua service**, không import repository/model của nhau (FK dùng tên bảng dạng chuỗi nên không cần import chéo; relationship chỉ trong cùng module, `lazy="raise"` để tránh truy vấn ngầm).
4. **Mọi lần gọi nguồn ngoài phải qua `record_query`** (kể cả lỗi/timeout) để trích dẫn và kiểm toán truy vết được. Client ngoài **chỉ đọc** (GET/HEAD; POST chỉ qua `_read_only_post` cho API tra cứu).
5. **Nhật ký kiểm toán bất biến (NFR-004):** trigger DB chặn UPDATE/DELETE trên `external_query_records`. Hệ quả: không xoá cứng workspace/run đã có nhật ký (chỉ chuyển `CLOSED`). Dọn dữ liệu test bằng `TRUNCATE`.
6. **Embedding 1024 chiều** (khớp `vector(1024)`): mặc định Qwen3-Embedding-0.6B. Đổi model/chiều cần migration cột `embedding` + `EMBEDDING_DIM`.
7. **Langfuse server v2** (chỉ cần Postgres cổng 5433 như sơ đồ) ↔ SDK `langfuse<3`. Muốn Langfuse v3 phải thêm ClickHouse/Redis/S3 vào compose.
8. `workspace.status = CLOSED` ⇒ không ai truy cập (kể cả admin ở endpoint thẩm định); endpoint quản trị dùng `allow_admin=True`.

## Chưa kiểm thử được trong môi trường tạo khung

Docker/compose, vLLM (GPU), MinIO, Redis/ARQ, Langfuse server **chưa chạy thử thực tế** ở đây (không có Docker/GPU). Đã kiểm chứng:
migration + trigger + model trên Postgres 16 + pgvector, 23 test (unit + tích hợp), API chạy thật bằng uvicorn, tìm kiếm vector, SSE.
Lần đầu `make up-dev` nếu lỗi, thường là: cờ `--task embed` của vLLM theo phiên bản (`deploy/docker-compose.yml`), tên checkpoint INT8 (`LLM_MODEL`, `VLLM_EXTRA_ARGS`).
