# Hệ thống Hỗ trợ Xác minh Thông tin trong Thẩm định Hồ sơ Vay Doanh nghiệp sử dụng Mô hình Ngôn ngữ Lớn (DATN_N6)

## Tổng quan & Định vị hệ thống

Dự án xây dựng một **trợ lý AI Agent hỗ trợ xác minh thông tin** phục vụ giai đoạn thẩm định hồ sơ vay khách hàng doanh nghiệp tại ngân hàng thương mại (khảo sát quy trình thực tế tại SHB, tham chiếu Luật Các tổ chức tín dụng năm 2024 và Thông tư 39/2016/TT-NHNN).

Trong thực tế, giai đoạn thẩm định tín dụng doanh nghiệp thường kéo dài từ vài tuần đến vài tháng do chuyên viên phải chuyển đổi liên tục giữa nhiều hệ thống (LOS, DMS, CIC, T24), đối chiếu thủ công báo cáo tài chính và chứng từ dễ lệch kỳ/pháp nhân/đơn vị, đồng thời khó truy vết ngược nguồn khi lập tờ trình và phản biện. Tuy nhiên, việc sử dụng trực tiếp các công cụ LLM phổ thông không đáp ứng được yêu cầu tuân thủ quy trình, bảo mật dữ liệu và khả năng giải trình của ngành ngân hàng.

Hệ thống được định vị là **công cụ hỗ trợ điều tra và xác minh có kiểm soát**, không thay thế vai trò và trách nhiệm pháp lý của chuyên viên thẩm định:

- **Khung nghiệp vụ chặt chẽ, LLM có thể thay thế:** Hệ thống định nghĩa sẵn quy trình, ràng buộc và công cụ xác minh; mô hình ngôn ngữ lớn đóng vai trò hiểu ngôn ngữ và lập kế hoạch điều tra linh hoạt, có thể thay đổi qua cấu hình mà không ảnh hưởng đến tính đúng đắn của nghiệp vụ.
- **Độ tin cậy và khả năng giải trình:** Mọi kết luận phải đi kèm bằng chứng trích nguồn tới đúng tài liệu/trang hoặc bản ghi có thật, mọi phép tính thực hiện qua công cụ tính toán, và khi thiếu căn cứ hoặc nguồn không truy cập được phải nêu rõ thay vì suy diễn.
- **Chỉ đọc, nội bộ và kiểm toán bất biến:** Hệ thống chỉ có quyền đọc (read-only) đối với các hệ thống nguồn (LOS, DMS, CIC, T24 — được mô phỏng theo cấu trúc thực tế trong phạm vi đồ án), định hướng triển khai trong hạ tầng ngân hàng (hoặc gói Enterprise có cam kết bảo mật), phân quyền theo vai trò và hồ sơ được giao, cùng nhật ký kiểm toán chỉ thêm dòng (append-only).

### Phạm vi hệ thống

**Trong phạm vi (In-Scope)** — áp dụng cho hồ sơ vay doanh nghiệp đã được RM khởi tạo trên LOS, có tài liệu trên DMS và được phân công thẩm định:

- **Chuyên viên thẩm định (`ANALYST`):**
  - Nhận **giấy làm việc thẩm định theo khối** đã được điền sơ bộ kèm tài liệu tham chiếu khi hồ sơ sẵn sàng; chỉnh sửa trực tiếp, đồng cộng tác, gộp bản theo khối và xem lịch sử phiên bản.
  - Đặt câu hỏi xác minh bằng ngôn ngữ tự nhiên để AI Agent tự lập kế hoạch điều tra, tra cứu và đối chiếu đa nguồn (hồ sơ DMS, CIC, T24, văn bản quy định), trả về kết luận kèm mức độ đủ căn cứ và trích dẫn kiểm chứng được.
  - Số hóa tài liệu (OCR) kèm đối chiếu song song với bản gốc; tra cứu trực tiếp DMS, CIC, T24 không qua Agent; lưu và đánh giá các câu trả lời quan trọng.
- **Quản trị viên / Trưởng phòng (`ADMIN`):**
  - Tiếp nhận hồ sơ từ LOS, kích hoạt chuẩn bị workspace, phân công/hủy phân công chuyên viên và đóng hồ sơ (giữ nguyên dữ liệu và nhật ký).
  - Quản lý kho văn bản quy định nội bộ và văn bản pháp luật theo ngày hiệu lực; quản lý mẫu thẩm định.
  - Theo dõi hiệu năng AI Agent và tra cứu nhật ký kiểm toán toàn bộ thao tác của người dùng và Agent.

**Ngoài phạm vi (Out-of-Scope)** — các tác vụ thuộc thẩm quyền, chuyên môn độc lập và trách nhiệm pháp lý của con người:

- Đưa ra kiến nghị hoặc quyết định cấp tín dụng; tự động soạn tờ trình tín dụng hoàn chỉnh.
- Định giá tài sản bảo đảm, ý kiến pháp chế, xếp hạng tín dụng nội bộ, kiểm tra giới hạn cấp tín dụng.
- Phần việc tiếp nhận khách hàng của RM, khảo sát thực địa, tra cứu đăng ký biện pháp bảo đảm ngoài ngân hàng và các bước sau phê duyệt (giải ngân, giám sát khoản vay).
- Ghi hoặc sửa dữ liệu trên các hệ thống nguồn, hoặc kết nối trực tiếp hệ thống vận hành thật của một ngân hàng cụ thể.

---

## Phần 1: Cấu trúc thư mục & Các thành phần dự án

Dự án được chia thành 3 tầng độc lập: **Hạ tầng nền tảng (Infrastructure)**, **Backend (API & Worker)** và **Frontend (User Portal & Admin Portal)**.

### 1.1. Các thành phần trong hệ thống

| Nhóm | Thành phần | Công nghệ | Cổng (Local Dev) | Vai trò trong hệ thống |
| :--- | :--- | :--- | :--- | :--- |
| **Hạ tầng (Chạy trong Docker)** | **PostgreSQL + pgvector** | PostgreSQL 16 (`pgvector`) | `5434` *(ánh xạ từ 5432)* | Lưu trữ dữ liệu quan hệ (20 bảng nghiệp vụ), vector tìm kiếm ngữ nghĩa (`vector(1024)`) và trigger kiểm toán bất biến. |
| | **Redis** | Redis 7 Alpine | `6379` | Hàng đợi thông điệp (Message Queue) điều phối các tác vụ nền cho ARQ Worker. |
| | **MinIO** | MinIO (S3-compatible) | `9000` (API)<br>`9001` (Console) | Lưu trữ tệp hồ sơ gốc (PDF, báo cáo tài chính, hồ sơ pháp lý) trong bucket `credit-docs` và cấp Presigned URL. |
| | **Langfuse** | Langfuse v2 + Postgres 16 | `3000` (Web UI)<br>`5433` (Langfuse DB) | Theo dõi (Observability), ghi vết (Tracing) các bước suy luận của AI Agent và lời gọi LLM. |
| **Backend (Chạy trên máy Host)** | **API Server (`api`)** | Python 3.12+, FastAPI, SQLAlchemy 2.0 (Async), Pydantic v2 | `8000` | Cung cấp RESTful API (`/api/v1`) và luồng phản hồi thời gian thực qua **SSE** (`/ask`). Xử lý xác thực JWT, phân quyền và điều phối nghiệp vụ. |
| | **Background Worker (`worker`)** | ARQ (Async Redis Queue) | *(Chạy nền)* | Xử lý tác vụ nặng bất đồng bộ: tải tài liệu $\rightarrow$ băm SHA-256 chống trùng $\rightarrow$ OCR $\rightarrow$ cắt nhỏ (chunking) $\rightarrow$ tạo vector embedding $\rightarrow$ lưu CSDL; đồng bộ dữ liệu từ LOS/DMS. |
| **Frontend (Chạy trên máy Host)** | **User Portal (`user-app`)** | React, TypeScript, Vite, Tailwind CSS v4, Zustand | `5173` | Cổng làm việc dành cho **Chuyên viên Thẩm định (`ANALYST`)**: quản lý hồ sơ được giao, xem tài liệu, tra cứu nguồn ngoài và hỏi đáp với AI Agent. |
| | **Admin Portal (`admin-app`)** | React, TypeScript, Vite, Tailwind CSS v4, Zustand | `5174` | Cổng quản trị dành cho **Quản trị viên (`ADMIN`)**: quản lý tài khoản, danh sách hồ sơ tín dụng, khởi tạo/phân công Workspace và tra cứu nhật ký kiểm toán. |
| **Dịch vụ ngoài (Tích hợp qua HTTP)** | **AI / LLM & Embedding** | Chuẩn OpenAI-compatible API (OpenRouter / Cloud / vLLM GPU rời) | *(Cấu hình qua `.env`)* | Cung cấp mô hình ngôn ngữ lớn (`LLM_MODEL`) cho Agent và mô hình nhúng 1024 chiều (`EMBEDDING_MODEL`) cho tìm kiếm ngữ nghĩa. |
| | **Nguồn dữ liệu ngân hàng** | LOS, DMS (Cloudflare R2), CIC, T24 | `mock` hoặc `real` | Các hệ thống core ngân hàng chỉ-đọc (Read-only). Ở chế độ `mock`, dữ liệu đọc trực tiếp từ thư mục `seed/`. |

---

### 1.2. Cấu trúc thư mục dự án

```text
DATN_N6/
├── backend/                        # Mã nguồn Backend (FastAPI + ARQ Worker + Alembic)
│   ├── app/
│   │   ├── api/                    # Định tuyến chung (router.py), Dependency (auth/role/workspace), Healthcheck, SSE
│   │   ├── core/                   # Cấu hình (.env), bảo mật (JWT/bcrypt), xử lý ngoại lệ, logging, Enums chuẩn
│   │   ├── infrastructure/         # Kết nối hạ tầng:
│   │   │   ├── database/           # AsyncSession, session_scope, BaseRepository
│   │   │   ├── redis/              # Kết nối Redis & hàng đợi ARQ
│   │   │   ├── storage/            # Tương tác MinIO / S3
│   │   │   ├── llm_gateway/        # Cổng gọi LLM chuẩn OpenAI-compatible
│   │   │   ├── observability/      # Tích hợp Langfuse tracing
│   │   │   ├── document_processing/# Pipeline xử lý tài liệu: OCR -> Chunker -> Embedder (1024-dim)
│   │   │   └── external/           # Adapter gọi nguồn ngoài (dms, cic, t24, los) gồm bản thật & mock_client
│   │   ├── modules/                # Các phân hệ nghiệp vụ (Clean/Modular Architecture):
│   │   │   ├── identity/           # Xác thực, người dùng, phân quyền (ADMIN, ANALYST)
│   │   │   ├── credit/             # Khách hàng doanh nghiệp & hồ sơ đề nghị cấp tín dụng
│   │   │   ├── workspace/          # Không gian làm việc thẩm định & phân quyền truy cập
│   │   │   ├── knowledge/          # Quản lý tài liệu, phân đoạn văn bản (chunks) & tìm kiếm vector cosine
│   │   │   ├── external_query/     # Tra cứu nguồn ngoài & ghi nhận nhật ký kiểm toán bất biến
│   │   │   ├── conversation/       # Luồng hội thoại (threads) & lượt tương tác (turns)
│   │   │   ├── investigation/      # Luồng chạy AI Agent (runs, steps, tools, evidence, citations)
│   │   │   └── audit/              # Truy xuất lịch sử kiểm toán hệ thống
│   │   │   *(Mỗi module gồm: controllers.py, dtos.py, services.py, repositories.py, models.py)*
│   │   ├── workers/                # Cấu hình ARQ Worker (arq_worker.py) & các tasks (ingest_document, sync_los, sync_dms)
│   │   ├── run_api.py              # Điểm khởi chạy FastAPI Server
│   │   └── run_worker.py           # Điểm khởi chạy ARQ Worker
│   ├── alembic/                    # Quản lý phiên bản Database (0001: khởi tạo từ schema.sql, 0002: tạo trigger)
│   ├── tests/                      # Unit tests & Integration tests (pytest)
│   ├── .env.example                # Mẫu cấu hình biến môi trường cho Backend & Docker
│   └── pyproject.toml              # Khai báo thư viện Python và cấu hình công cụ (Ruff, Pytest)
│
├── frontend/                       # Mã nguồn Frontend (2 ứng dụng SPA độc lập)
│   ├── shared-types/               # Các Enum trạng thái dùng chung cho toàn bộ Frontend (khớp 1-1 với Backend)
│   ├── user-app/                   # Giao diện Chuyên viên Thẩm định (ANALYST) — Cổng 5173
│   └── admin-app/                  # Giao diện Quản trị viên (ADMIN) — Cổng 5174
│   *(Mỗi app gồm: src/app/router.tsx, pages/, components/, services/, types/, hooks/, stores/, lib/api-client.ts)*
│
├── deploy/                         # Cấu hình triển khai & Docker
│   ├── docker-compose.yml          # Cấu hình Docker tiêu chuẩn
│   ├── docker-compose.dev.yml      # Ghi đè cho môi trường Dev (mở cổng DB 5434, Redis 6379 ra máy host)
│   └── nginx/                      # Cấu hình Nginx Gateway (tắt buffering cho luồng SSE)
│
├── seed/                           # Dữ liệu mẫu phục vụ phát triển và chế độEXTERNAL_MODE=mock (los, cic, t24, dms)
├── scripts/                        # Script tiện ích: nạp dữ liệu mẫu (seed.py), đồng bộ dữ liệu lên R2 (publish_r2.py)
├── docs/                           # Tài liệu đặc tả, sơ đồ kiến trúc và file chuẩn `schema.sql`
├── evals/                          # Bộ kịch bản đánh giá chất lượng AI Agent
└── Makefile                        # Tập hợp các lệnh tắt điều khiển toàn bộ dự án
```

---

## Phần 2: Hướng dẫn chạy chế độ Phát triển (Dev Mode) trên Windows

Trong quá trình phát triển, để **dễ sửa code, debug trực tiếp và nhận Hot-Reload tức thì**, chúng ta **KHÔNG đóng gói Backend/Frontend vào Docker** mà áp dụng mô hình lai (Hybrid Local Dev):
1. **Hạ tầng nền tảng** (`postgres`, `redis`, `minio`, `langfuse`) chạy ngầm trong **Docker** thông qua lệnh `make infra`.
2. **Các thành phần ứng dụng** (`api`, `worker`, `user-app`, `admin-app`) chạy **thủ công trên từng cửa sổ Terminal của Windows**.

---

### 2.1. Chuẩn bị môi trường trên máy Windows

1. **Docker Desktop for Windows**: Cài đặt và khởi động sẵn (đảm bảo Docker Engine đang ở trạng thái *Running*).
2. **Python `>= 3.12`**: Cài đặt từ trang chủ Python (nhớ tích chọn *"Add python.exe to PATH"*).
3. **Node.js (Bản LTS `>= 20`)**: Để chạy 2 ứng dụng Frontend (`npm`).
4. **Terminal: Bắt buộc dùng `Git Bash` trong IDE**:
   - Mọi IDE (VS Code, Cursor, PyCharm, Antigravity...) trên Windows đều tích hợp sẵn **Git Bash** (đi kèm khi cài Git).
   - Mở Terminal trong IDE $\rightarrow$ Chọn profile **Git Bash** (thay vì PowerShell/CMD) để đồng bộ hoàn toàn với cấu hình `SHELL := /bin/bash` trong `Makefile` và tránh xung đột đường dẫn trên Windows.

---

### 2.2. Thiết lập lần đầu (Chỉ làm khi mới clone dự án hoặc khi đổi cấu trúc DB/thư viện)

Mở **Git Bash** tại thư mục gốc của dự án (`DATN_N6/`):

#### Bước 1: Tạo và cấu hình file môi trường `backend/.env`

```bash
make env
```

Sau khi lệnh tạo xong file `backend/.env`, mở file này lên để kiểm tra các thông số (mặc định đã cấu hình sẵn để chạy trên `localhost`):
- `POSTGRES_PORT=5434` và `DATABASE_URL=postgresql+asyncpg://credit:credit@localhost:5434/credit` *(dùng cổng `5434` để tránh đụng PostgreSQL cài sẵn ở cổng `5432` trên máy)*.
- `LLM_BASE_URL`, `LLM_API_KEY`, `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`: Điền API Key (ví dụ OpenRouter) hoặc địa chỉ IP máy chủ GPU của nhóm.
- `EXTERNAL_MODE=mock`: Giữ nguyên `mock` để lấy dữ liệu giả lập từ thư mục `seed/` mà không cần kết nối hệ thống ngoài.

---

#### Bước 2: Bật cụm Hạ tầng trong Docker (`make infra`)

Chỉ khởi động 5 container hạ tầng (`postgres`, `redis`, `minio`, `langfuse-db`, `langfuse`):

```bash
make infra
```

> Đợi khoảng 10–15 giây để PostgreSQL và MinIO khởi động hoàn tất (trạng thái `healthy`). Có thể kiểm tra nhanh bằng lệnh:
> ```bash
> make ps
> ```

---

#### Bước 3: Cài đặt thư viện cho Backend & Frontend

**1. Tạo môi trường ảo Python (`.venv`) tại thư mục gốc và cài đặt thư viện Backend:**

```bash
# Tạo virtual environment tại thư mục gốc DATN_N6/.venv
python -m venv .venv

# Kích hoạt môi trường ảo trên Git Bash (Windows)
source .venv/Scripts/activate

# Cài đặt toàn bộ thư viện Backend + bộ công cụ dev (pytest, ruff)
make install
```
*(Lưu ý: `Makefile` đã tự động trỏ tới `.venv/Scripts/python.exe` khi phát hiện thư mục `.venv` ở gốc dự án).*

**2. Cài đặt thư viện Node.js cho cả 2 ứng dụng Frontend (`user-app` và `admin-app`):**

```bash
make fe-install
```

---

#### Bước 4: Khởi tạo CSDL (Migration) & Nạp dữ liệu mẫu (Seed)

Đảm bảo Docker hạ tầng (`make infra`) đang chạy:

**1. Chạy Migration để tạo toàn bộ 20 bảng và Trigger kiểm toán:**
```bash
make migrate
```

**2. Nạp dữ liệu mẫu vào PostgreSQL:**
- **Nạp dữ liệu kèm sẵn Workspace mẫu đã phân công cho Analyst (Khuyên dùng khi dev):**
  ```bash
  make seed-demo
  ```
- **Hoặc chỉ nạp dữ liệu nền và danh sách hồ sơ vay (chưa tạo Workspace):**
  ```bash
  make seed
  ```

---

### 2.3. Chạy thủ công từng thành phần trong quá trình phát triển

Khi code hàng ngày, sau khi đảm bảo Docker hạ tầng đã bật (`make infra`), bạn mở các tab **Git Bash** riêng biệt trên IDE cho những thành phần mình cần làm việc:

#### 1. Chạy Backend API Server (Tab Git Bash 1)
Chạy FastAPI với chế độ `--reload` (tự động nạp lại ngay khi bạn lưu file `.py`):

```bash
make run-api
```
- **Kiểm tra:** Mở trình duyệt vào [http://localhost:8000/docs](http://localhost:8000/docs) (Swagger UI) hoặc [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health).

---

#### 2. Chạy Background Worker — ARQ (Tab Git Bash 2)
Cần bật khi bạn phát triển/kiểm thử tính năng **tải lên tài liệu, OCR, băm chunk, nhúng vector (embedding)** hoặc **đồng bộ dữ liệu LOS/DMS**:

```bash
make run-worker
```
> **Lưu ý:** ARQ Worker không tự reload khi sửa code Python. Nếu bạn sửa code trong `backend/app/workers/` hoặc `document_processing/`, hãy nhấn `Ctrl + C` ở terminal này và chạy lại `make run-worker`.

---

#### 3. Chạy Giao diện Chuyên viên — User Portal (Tab Git Bash 3)
Phục vụ phát triển giao diện của `ANALYST` với Vite HMR (Hot Module Replacement):

```bash
make run-user
```
- **Truy cập tại:** [http://localhost:5173](http://localhost:5173)

---

#### 4. Chạy Giao diện Quản trị — Admin Portal (Tab Git Bash 4)
Phục vụ phát triển giao diện của `ADMIN` với Vite HMR:

```bash
make run-admin
```
- **Truy cập tại:** [http://localhost:5174](http://localhost:5174)

---

### 2.4. Bảng tra cứu nhanh Địa chỉ & Tài khoản Dev

| Dịch vụ / Giao diện | Địa chỉ truy cập (URL) | Tài khoản đăng nhập mặc định (Dev) |
| :--- | :--- | :--- |
| **User Portal (Analyst FE)** | [http://localhost:5173](http://localhost:5173) | `analyst` / `analyst123` |
| **Admin Portal (Admin FE)** | [http://localhost:5174](http://localhost:5174) | `admin` / `admin123` |
| **Backend API & Swagger Docs** | [http://localhost:8000/docs](http://localhost:8000/docs) | Dùng nút **Authorize** hoặc gọi `/api/v1/auth/login` |
| **MinIO Console (Quản lý file)** | [http://localhost:9001](http://localhost:9001) | `minioadmin` / `minioadmin` |
| **Langfuse UI (LLM Tracing)** | [http://localhost:3000](http://localhost:3000) | `admin@local.dev` / `admin12345` |
| **PostgreSQL (Kết nối qua DBeaver/pgAdmin)** | `localhost:5434` (DB: `credit`) | `credit` / `credit` |
| **Redis** | `localhost:6379` | *(Không mật khẩu)* |

---

### 2.5. Các lệnh kiểm tra chất lượng & Quản lý Database thường dùng

| Mục đích | Lệnh chạy trên Git Bash |
| :--- | :--- |
| **Liệt kê toàn bộ lệnh hỗ trợ** | `make help` |
| **Chạy Unit Test** (không cần DB) | `make test-unit` |
| **Chạy toàn bộ Test** | `make test` |
| **Kiểm tra lỗi cú pháp & style (Ruff)** | `make lint` |
| **Tự động format code Python** | `make fmt` |
| **Kiểm tra Model có khớp DB không** | `make db-check` |
| **Tạo file Migration mới khi sửa Model** | `make migration m="mo_ta_thay_doi"` |
| **Lùi 1 phiên bản Migration** | `make migrate-down` |
| **Tắt các container Docker (giữ dữ liệu)** | `make down` |
| **Tắt Docker và XOÁ SẠCH volume dữ liệu** | `make nuke` |

---

## Phần 3: Các quy ước kỹ thuật quan trọng khi phát triển

1. **`schema.sql` là nguồn chuẩn:** Migration `0001` thực thi trực tiếp file `docs/schema.sql`. Khi cần thay đổi cấu trúc bảng, sửa Model tương ứng, tạo migration mới (`make migration m="..."`), và đảm bảo `make db-check` báo không còn khác biệt.
2. **Quản lý Transaction (`AsyncSession`):** Dependency `get_session()` tự động `commit` khi request hoàn tất thành công và `rollback` khi xảy ra ngoại lệ. Tầng `Service` **không gọi `commit()`**, chỉ gọi `flush()` khi cần lấy ID/giá trị sinh tự động. Với các luồng kéo dài (SSE/Agent, Worker), sử dụng `session_scope()` để đóng/mở các transaction ngắn độc lập.
3. **Tính độc lập giữa các Module:** Các module trong `backend/app/modules/` chỉ giao tiếp với nhau thông qua **Service**, tuyệt đối không import trực tiếp `Repository` hay `Model` của module khác (`lazy="raise"` được bật mặc định để ngăn truy vấn ngầm ngoài ý muốn).
4. **Kiểm toán mọi truy vấn nguồn ngoài:** Mọi lời gọi tới hệ thống bên ngoài (LOS, DMS, CIC, T24) bắt buộc đi qua `ExternalQueryService.record_query` (kể cả khi timeout hoặc lỗi) để phục vụ trích dẫn bằng chứng và truy vết kiểm toán.
5. **Nhật ký kiểm toán bất biến (NFR-004):** Database có trigger chặn lệnh `UPDATE` và `DELETE` trên bảng `external_query_records`. Không xoá cứng (`DELETE`) các Workspace hoặc Investigation Run đã phát sinh nhật ký mà chỉ chuyển trạng thái sang `CLOSED`.
6. **Chiều Vector Embedding cố định `1024`:** Cột vector trong pgvector được định nghĩa là `vector(1024)`. Khi thay đổi mô hình Embedding trong `.env`, cần đảm bảo mô hình xuất ra đúng 1024 chiều.
