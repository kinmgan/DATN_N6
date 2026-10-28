# Kiến trúc hệ thống

## 1. Tổng quan
Clean/Layered Architecture, **package-by-feature**, 2 entrypoint dùng chung 1 image:

```mermaid
flowchart LR
    UI[Frontend React] --> NG[Nginx gateway<br/>proxy_buffering off cho SSE]
    NG --> API[FastAPI run_api.py]
    API --> PG[(PostgreSQL + pgvector)]
    API --> RD[(Redis)]
    API --> S3[(MinIO)]
    API --> LLM[vLLM / OpenAI API]
    API --> LF[Langfuse]
    API --> EXT[External Gateway<br/>CIC / T24 / DMS / LOS]
    RD --> WK[ARQ worker run_worker.py]
    WK --> PG
    WK --> S3
    WK --> EXT
```

## 2. Phân tầng trong `backend/app`
| Tầng | Thư mục | Trách nhiệm |
|---|---|---|
| Entrypoint | `run_api.py`, `run_worker.py` | Khởi tạo FastAPI / ARQ |
| API glue | `api/` | Gom router, dependencies (auth, workspace), health |
| Modules | `modules/<feature>/{controllers,dtos,services,repositories,models}` | Nghiệp vụ theo feature |
| Infrastructure | `infrastructure/` | DB, Redis, MinIO, LLM, Langfuse, document processing, external gateway |
| Core | `core/` | Config, security primitive, exceptions, logging, enums — không có kết nối kỹ thuật |
| Workers | `workers/` | Lớp mỏng gọi service/infrastructure |

**Quy tắc phụ thuộc**
- `controllers → services → repositories → models`.
- Module chỉ gọi nhau qua **services**, không import repository/model của nhau (FK giữa module chỉ khai báo bằng tên bảng, không dùng `relationship`).
- `infrastructure` không import từ `modules` (ngoại lệ duy nhất: `model_registry.py` để Alembic nạp metadata).
- Worker và API dùng chung services.

## 3. Module ↔ bảng CSDL
| Module | Bảng | Use case |
|---|---|---|
| identity | `users` | UC-00 |
| credit | `companies`, `credit_applications` | UC-01 |
| workspace | `workspaces`, `workspace_assignments`, `source_documents` | UC-01, 02, 05b |
| knowledge | `knowledge_categories`, `knowledge_documents`, `knowledge_document_versions`, `document_contents`, `document_chunks` | UC-03 |
| external_query | `external_source_systems`, `external_query_records` | UC-05 |
| conversation | `conversation_threads`, `interaction_turns`, `bookmarks`, `feedbacks` | UC-08, 09, 10 |
| investigation | `investigation_runs`, `evidences`, `citations`, `citation_references` | UC-06, 07 |
| audit | (đọc `external_query_records`) | UC-04 |

`document_contents` và `document_chunks` nằm ở module `knowledge` nhưng được `workspace.source_documents` dùng chung → truy cập qua `KnowledgeService`/service ingestion, không import model trực tiếp.

Model nằm ở `modules/<m>/models/*.py`, ánh xạ 1-1 với [`schema.sql`](../../schema.sql) (cột, kiểu, CHECK, UNIQUE, index, tên enum). Enum Python ở `core/enums.py`.

## 4. Cơ sở dữ liệu & migration
- Migration `0001`: chạy `alembic/sql/0001_initial_schema.sql` (bản sao `schema.sql` bỏ `BEGIN/COMMIT`) → cài `pgvector`, enum, bảng, index HNSW.
- Migration `0002`: trigger `forbid_audit_mutation` chặn UPDATE/DELETE trên `external_query_records` (append-only).
- Alembic dùng driver sync (`psycopg`), ứng dụng dùng `asyncpg`.
- Thay đổi schema sau này: sửa model rồi `alembic revision --autogenerate -m "..."`. Nếu đổi số chiều embedding phải sửa cả `Vector(1024)` và migration mới.

## 5. Hạ tầng dùng chung
- `infrastructure/database.py`: `Base`, async engine, `get_session` (service tự commit/rollback).
- `infrastructure/base_repository.py`: CRUD generic (`get/list/add/create/update/delete`).
- `infrastructure/external/base_client.py`: timeout, retry (tenacity), circuit breaker, **chỉ cho phép GET/HEAD**. Mỗi hệ thống có `client.py` (thật) + `mock_client.py`; `get_<sys>_client()` chọn theo `EXTERNAL_USE_MOCK`.
- `infrastructure/llm_gateway/client.py`: `AsyncOpenAI` cho LLM và embedding.
- `infrastructure/storage/client.py`: MinIO (put/get/presign, ensure bucket).
- `infrastructure/observability/langfuse_client.py`: Langfuse (tắt nếu thiếu key).
- `infrastructure/document_processing/`: `ocr.py`, `chunker.py`, `embedder.py` (stub).

## 6. Luồng quan trọng (để bạn implement)
**Hỏi đáp (UC-06):** `POST` tạo turn → scope check → tạo `InvestigationRun` → vòng ReAct (tools read-only, tối đa `AGENT_MAX_STEPS`, timeout `AGENT_RUN_TIMEOUT_SECONDS`) → evidence/citation/citation_reference → stream SSE. Chạy trong API process; Nginx đã tắt buffering.

**Tra cứu ngoài (UC-05):** kiểm tra quyền workspace → gọi gateway → ghi `external_query_records` **trong cùng giao dịch** → lỗi ghi = rollback, không trả kết quả (`AuditWriteError`).

**Ingestion:** upload MinIO → SHA-256 → trùng `content_hash` thì tái sử dụng → job ARQ `ingest_document`: OCR → chunk → embed → `INDEXED`/`FAILED`.

## 7. Cross-cutting
- **Logging:** `RequestIdMiddleware` gán `X-Request-ID`, mọi log có `[request_id]`.
- **Lỗi:** `AppError` + subclass (`NotFound`, `Forbidden`, `ExternalSourceError`, `AuditWriteError`...), handler trả `{"error":{code,message,details}}`.
- **Bảo mật:** Argon2id + JWT (hết hạn `JWT_EXPIRE_HOURS`). Phân quyền ở `api/deps.py` (stub).
- **Health:** `/health` (liveness), `/ready` (DB + Redis).

## 8. Deploy
`deploy/docker-compose.yml`: postgres(pgvector) · langfuse-db(5433) · langfuse(3001) · minio(9000/9001) · redis · vllm + vllm-embedding (profile `gpu`) · api · worker · nginx(80). `docker-compose.dev.yml`: hot reload, mock external.
