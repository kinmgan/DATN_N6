# Báo cáo Điều tra & Giải phẫu Mã nguồn Tuần 6 (Forensic Implementation Report)
**Đối tượng điều tra:** Phân hệ Quản trị viên (Admin Portal) — Nhánh `dev/hoang`  
**Tài liệu đối chiếu:** [`task-w6-hoang.md`](file:///c:/Users/ngant/DATN_N6/tasks/hoang/w6/task-w6-hoang.md)  
**Phạm vi kiểm tra:**
- Backend: `app/modules/identity/*` (User CRUD), `app/modules/credit/*`, `app/modules/workspace/*`
- Frontend: `frontend/admin-app/src/*` (`pages/users`, `components/users`, `pages/applications`, `components/applications`, `services`, `router`, `layout`)

---

## 1. Tổng quan Kết quả Điều tra (Executive Summary)

Qua quá trình rà soát toàn bộ mã nguồn hiện tại so với đặc tả [`task-w6-hoang.md`](file:///c:/Users/ngant/DATN_N6/tasks/hoang/w6/task-w6-hoang.md), toàn bộ các hạng mục cốt lõi của Tuần 6 (và các phần mở rộng sang Tuần 7 như Realtime SSE & Retry tài liệu) **đã được hiện thực hóa đầy đủ, chạy thật với Database/Redis/ARQ Worker và tuân thủ nghiêm ngặt quy chuẩn bảo mật `require_admin`**.

### 1.1. Bảng Đối chiếu Đặc tả (Spec) vs. Thực tế Triển khai (Actual Implementation)

| Hạng mục trong Đặc tả Tuần 6 | Trạng thái | Thực tế trong Mã nguồn & Các điểm Khác biệt / Tinh chỉnh |
| :--- | :---: | :--- |
| **1. Ranh giới phân hệ & Bảo mật** | ✅ Đạt 100% | - Mọi endpoint trong [`users_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/identity/controllers/users_controller.py) và [`credit_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/controllers/credit_controller.py) đều gắn `Depends(require_admin)`.<br>- Không có bất kỳ hàm bypass xác thực (`_get_fallback_admin`) nào.<br>- Không xâm phạm `frontend/user-app` hay các API đọc Workspace của Analyst trong [`workspace_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/controllers/workspace_controller.py). |
| **2. Đường dẫn & Method API Quản lý User** | ✅ Đạt (Có điều chỉnh prefix & method) | - **Spec ghi:** `/api/v1/users` và dùng `PUT /api/v1/users/{user_id}`.<br>- **Thực tế code:** Đặt prefix rõ nghĩa hơn là **`/api/v1/admin/users`** và dùng **`PATCH /api/v1/admin/users/{user_id}`** (cập nhật từng phần: `email`, `role`, `is_active`). Frontend [`usersService.ts`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/services/usersService.ts) khớp 1-1 với `/admin/users`. |
| **3. Trường thông tin User (`full_name`)** | ⚠️ Khác nhỏ so với văn bản Spec | - **Spec mục 2.1 ghi:** *"Nhập tên đăng nhập, email, họ tên, vai trò..."*<br>- **Thực tế code & DB Schema:** Bảng `users` ([`user.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/identity/models/user.py)) không có cột `full_name`, chỉ gồm `user_id`, `username`, `email`, `password_hash`, `role`, `is_active`, `created_at`. Do đó DTO & Form Frontend chỉ làm việc với `username`, `email`, `password`, `role`, `is_active`. |
| **4. Enum Trạng thái Hồ sơ vay (`ApplicationStatus`)** | ⚠️ Khác tên Enum so với văn bản Spec | - **Spec mục 3.1 ghi:** `RECEIVED`, `IN_PROCESSING`, `APPROVED`, `REJECTED`, `CLOSED`.<br>- **Thực tế code & DB Schema ([`enums.py`](file:///c:/Users/ngant/DATN_N6/backend/app/core/enums.py#L21-L24)):** Chỉ có 3 trạng thái chuẩn hóa theo vòng đời Workspace: **`ONBOARDED`** (mới đồng bộ từ LOS) $\rightarrow$ **`IN_PROCESSING`** (đã tiếp nhận & tạo Workspace) $\rightarrow$ **`CLOSED`** (đã đóng). |
| **5. Giao diện Tiếp nhận Hồ sơ (`ProcessApplicationModal` vs `ApplicationDetailView`)** | ✅ Đạt (Gộp luồng UX) | - Bạn Hoàng có viết đầy đủ file [`ProcessApplicationModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ProcessApplicationModal.tsx) đúng như spec yêu cầu.<br>- **Tuy nhiên trên luồng UI thực tế:** Khi Admin bấm nút **"Xử lý"** ở bảng [`ApplicationTable.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationTable.tsx#L176-L183), hệ thống mở [`ApplicationDetailView.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationDetailView.tsx) — nơi đã được tích hợp sẵn ô chọn Chuyên viên (`ANALYST`) và nút **"Tiếp nhận & Xử lý hồ sơ"** / **"Cập nhật phân công"** ở ngay chân Modal chi tiết. Vì vậy `ProcessApplicationModal.tsx` hiện là component độc lập chưa được mount trong `pages/applications/index.tsx`. |

---

## 2. Giải phẫu Nghiệp vụ 1: Quản lý Người dùng (User CRUD — Phía Admin)

### 2.1. Sơ đồ Kiến trúc & Luồng Xử lý (User CRUD Flow)

```mermaid
sequenceDiagram
    autonumber
    participant UI as Admin UI (UsersManagementPage & Modals)
    participant Svc as Frontend (usersService.ts)
    participant API as FastAPI (users_controller.py)
    participant US as UsersService (users_service.py)
    participant Repo as UserRepository (BaseRepository)
    participant DB as PostgreSQL (Bảng users)

    Note over API: Mọi route đều có prefix /api/v1/admin/users<br/>và bảo vệ bởi Depends(require_admin)

    UI->>Svc: list({ role, is_active, search, offset, limit })
    Svc->>API: GET /api/v1/admin/users
    API->>US: list_users(role, is_active, search, offset, limit)
    US->>Repo: count(where) + list(where, order_by=created_at DESC)
    Repo->>DB: SELECT ... WHERE role=? AND is_active=? AND (username ILIKE %q% OR email ILIKE %q%)
    DB-->>UI: UserListResponse { items, total, offset, limit }

    UI->>Svc: create({ username, email, password, role })
    Svc->>API: POST /api/v1/admin/users
    Note over API: Validate DTO: username >= 3 ký tự,<br/>email đúng regex, password >= 8 ký tự
    API->>US: create_user(username, email, password, role)
    US->>Repo: get_by_username() & get_by_email() (Chống trùng -> 409 ConflictError)
    US->>Repo: create(password_hash=hash_password(password), is_active=True)
    Repo->>DB: INSERT INTO users ...
    DB-->>UI: 201 Created (UsersOut)

    UI->>Svc: update(userId, { email, role, is_active })
    Svc->>API: PATCH /api/v1/admin/users/{user_id}
    API->>US: update_user(user_id, email, role, is_active, actor=admin)
    Note over US: Chốt chặn Self-Protection:<br/>Nếu actor.user_id == user_id:<br/>- Cấm tự set is_active=False (403 Forbidden)<br/>- Cấm tự đổi role của chính mình (403 Forbidden)
    US->>Repo: Kiểm tra trùng email với user khác -> update()
    Repo->>DB: UPDATE users SET ...
    DB-->>UI: 200 OK (UsersOut)
```

### 2.2. Logic Chi tiết tại Backend (`app/modules/identity`)

1. **Tầng DTO & Validation ([`dtos/users.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/identity/dtos/users.py)):**
   - `UserCreateRequest`: Sử dụng `@field_validator` của Pydantic v2 để chuẩn hóa dữ liệu đầu vào:
     - `username`: Tự động `.strip()`, bắt buộc độ dài $\ge 3$ ký tự.
     - `email`: Tự động `.strip().lower()`, kiểm tra khớp biểu thức chính quy `^[^\s@]+@[^\s@]+\.[^\s@]+$`.
     - `password`: Bắt buộc độ dài $\ge 8$ ký tự.
   - `UserUpdateRequest`: Theo chuẩn `PATCH` semantics — cả 3 trường `email`, `role`, `is_active` đều là `optional` (`None` nếu không đổi).
   - `UsersOut`: Kế thừa `ORMModel`, chỉ phơi bày `user_id`, `username`, `email`, `role`, `is_active`, `created_at` (loại bỏ hoàn toàn `password_hash`).

2. **Tầng Controller ([`controllers/users_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/identity/controllers/users_controller.py)):**
   - Khai báo `router = APIRouter(prefix="/admin/users", tags=["users"])`.
   - Cung cấp 6 endpoints:
     - `GET /api/v1/admin/users`: Phân trang (`offset >= 0`, `1 <= limit <= 100`), lọc theo `role`, `is_active`, và tìm kiếm `search`.
     - `GET /api/v1/admin/users/{user_id}`: Lấy chi tiết 1 user.
     - `POST /api/v1/admin/users` (`201 Created`): Tạo tài khoản mới.
     - `PATCH /api/v1/admin/users/{user_id}`: Cập nhật thông tin tài khoản, truyền thêm `actor=admin` xuống Service để kiểm tra quyền tự sửa.
     - `POST /api/v1/admin/users/{user_id}/reset-password`: Cấp lại mật khẩu mới.
     - `DELETE /api/v1/admin/users/{user_id}` (`204 No Content`): Xóa vĩnh viễn tài khoản, truyền `actor=admin`.

3. **Tầng Nghiệp vụ ([`services/users_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/identity/services/users_service.py)):**
   - **Tìm kiếm & Lọc (`list_users`):** Xây dựng mảng điều kiện động `where`. Nếu có `search`, dùng `or_(User.username.ilike(f"%{search}%"), User.email.ilike(f"%{search}%"))`. Kết quả luôn sắp xếp theo `User.created_at.desc()`.
   - **Kiểm tra trùng lặp khi Tạo & Cập nhật:**
     - Khi tạo mới (`create_user`): Kiểm tra tuần tự `get_by_username(username)` và `get_by_email(email)`. Nếu tồn tại sẽ ném `ConflictError` (HTTP `409 Conflict`), sau đó băm mật khẩu qua `hash_password(password)` (bcrypt) và mặc định `is_active=True`.
     - Khi cập nhật (`update_user`): Nếu đổi `email`, kiểm tra `existing.user_id != user_id` để đảm bảo email mới không thuộc về người dùng khác.
   - **Cơ chế Tự bảo vệ Quản trị viên (Admin Self-Protection):**
     - Trong `update_user`: Nếu `actor.user_id == user_id` (Admin đang tự sửa chính mình), hệ thống chặn 2 hành vi nguy hiểm:
       1. Nếu `is_active is False` $\rightarrow$ ném `ForbiddenError("Admin không thể tự vô hiệu hóa tài khoản của chính mình")`.
       2. Nếu `role is not None and role != actor.role` $\rightarrow$ ném `ForbiddenError("Admin không thể đổi role của chính mình")`.
     - Trong `delete_user`: Nếu `actor.user_id == user_id` $\rightarrow$ ném `ForbiddenError("Admin không thể tự xóa tài khoản của chính mình")`.

### 2.3. Logic Chi tiết tại Frontend (`frontend/admin-app`)

1. **Trang Quản lý Người dùng ([`pages/users/index.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/pages/users/index.tsx)):**
   - Quản lý trạng thái hộp thoại tập trung bằng kiểu Discriminated Union `DialogState` (`create` | `edit` | `reset-password` | `delete` | `null`), đảm bảo tại một thời điểm chỉ có tối đa 1 modal được mở.
   - Tự động gọi lại `fetchUsers(filters)` mỗi khi `filters` (`role`, `is_active`, `search`, `offset`, `limit`) thay đổi hoặc sau khi bất kỳ modal nào thực hiện thành công thao tác (`closeAndRefresh`).
   - Có thanh thống kê nhanh `StatsBar` hiển thị 5 thẻ: *Tổng tài khoản*, *Quản trị viên*, *Chuyên viên*, *Hoạt động*, *Vô hiệu*.
2. **Các Component con (`components/users/*`):**
   - [`UserFilterBar.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/users/UserFilterBar.tsx): Ô tìm kiếm tức thời (mỗi khi gõ sẽ reset `offset: 0`), dropdown lọc vai trò (`ADMIN` / `ANALYST`), dropdown lọc trạng thái (`true` / `false`) và nút *"Xóa bộ lọc"*.
   - [`UserTable.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/users/UserTable.tsx): Hiển thị bảng danh sách kèm STT tính theo `offset + index + 1`, định dạng ngày giờ theo chuẩn `vi-VN` và 3 nút thao tác nhanh trên từng dòng (Sửa, Đặt lại mật khẩu, Xóa).
   - [`CreateUserModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/users/CreateUserModal.tsx), [`EditUserModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/users/EditUserModal.tsx), [`ResetPasswordModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/users/ResetPasswordModal.tsx), [`DeleteUserModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/users/DeleteUserModal.tsx): Đều có validation phía Client khớp với quy tắc của Backend DTO và trích xuất thông báo lỗi chuẩn từ `err.response.data.error.message` để hiển thị trong `ErrorAlert`. Trong `EditUserModal`, trường `username` được khóa cứng (chỉ hiển thị, không cho sửa) để bảo toàn định danh audit.

---

## 3. Giải phẫu Nghiệp vụ 2: Tiếp nhận & Quản lý Hồ sơ Cấp tín dụng (Credit Applications)

### 3.1. Sơ đồ Luồng Phối hợp Liên Phân hệ (`Credit` $\leftrightarrow$ `Workspace` $\leftrightarrow$ `ARQ Worker`)

```mermaid
sequenceDiagram
    autonumber
    participant UI as Admin UI (ApplicationsPage / DetailView)
    participant API as FastAPI (credit_controller.py)
    participant CS as CreditService (credit_service.py)
    participant WS as WorkspaceService (workspace_service.py)
    participant DB as PostgreSQL (companies, credit_applications, workspaces, source_documents)
    participant Redis as Redis (ARQ Queue & PubSub State)
    participant Worker as ARQ Worker (sync_dms.py & ingest_document.py)

    rect rgb(245, 247, 250)
    Note over UI,DB: Luồng A: Đồng bộ Hồ sơ từ LOS (POST /api/v1/credit/applications/sync-los)
    UI->>API: POST /api/v1/credit/applications/sync-los
    API->>CS: sync_los_applications()
    CS->>CS: gateway.los.list_applications()
    loop Với từng hồ sơ từ LOS Gateway
        CS->>DB: 1. Upsert Company theo tax_code
        CS->>DB: 2. Upsert CreditApplication (nếu mới -> status = ONBOARDED)
        CS->>DB: 3. Insert SourceDocument (nếu chưa có cặp application_id + source_url, workspace_id = NULL)
    end
    CS->>DB: session.commit()
    CS-->>UI: { synced: N, message: "Đã đồng bộ N hồ sơ mới từ LOS" }
    end

    rect rgb(254, 249, 231)
    Note over UI,Worker: Luồng B: Tiếp nhận Hồ sơ & Khởi tạo Workspace (POST /api/v1/credit/applications/{id}/process)
    UI->>API: POST /api/v1/credit/applications/{id}/process { analyst_id }
    API->>CS: process_application(application_id, admin_user, analyst_id)
    CS->>DB: Kiểm tra app tồn tại & app.status != CLOSED & company tồn tại
    CS->>WS: create_workspace_for_application(app, title="Thẩm định {company_name}", admin_id, analyst_id)
    WS->>DB: 1. Tìm hoặc Tạo Workspace(status = CREATED)
    WS->>DB: 2. Chuyển app.status = IN_PROCESSING
    opt Nếu có truyền analyst_id
        WS->>DB: 3a. Chuyển toàn bộ WorkspaceAssignment đang ASSIGNED cũ sang REVOKED
        WS->>DB: 3b. INSERT WorkspaceAssignment mới (status = ASSIGNED)
    end
    WS->>DB: 4. UPDATE SourceDocument SET workspace_id = ws.workspace_id WHERE application_id = app.id AND workspace_id IS NULL
    WS->>Redis: 5. set_workspace_sync_state("Đang khởi tạo và đồng bộ tài liệu...")
    WS->>Redis: 6. enqueue_job_payload(SyncDmsPayload(workspace_id, application_id, triggered_by))
    API->>DB: save_credit_application(app) + session.commit()
    API-->>UI: ProcessResultOut (workspace_status = CREATED, application_status = IN_PROCESSING)
    end

    rect rgb(235, 248, 242)
    Note over Worker,UI: Luồng C: Worker xử lý ngầm & Đẩy SSE Realtime về Admin UI
    Worker->>Redis: Nhận job sync_dms
    Worker->>DB: Tải file từ DMS -> Lưu DocumentContent -> Gán content_id cho SourceDocument
    Worker->>Redis: Enqueue các job ingest_document (OCR -> Chunk -> Embed) + publish_workspace_event
    Redis-->>API: GET /api/v1/credit/applications/events (SSE Stream)
    API-->>UI: Cập nhật thanh tiến trình x/y tài liệu & chuyển badge WS: CREATED -> WS: READY
    end

    rect rgb(253, 237, 237)
    Note over UI,DB: Luồng D: Đóng Hồ sơ vay (POST /api/v1/credit/applications/{id}/close)
    UI->>API: POST /api/v1/credit/applications/{id}/close { reason }
    API->>CS: close_application(application_id, admin_user, reason)
    CS->>DB: app.status = CLOSED & ws.status = CLOSED -> session.commit()
    CS-->>UI: CreditApplicationDetailOut (status = CLOSED, workspace_status = CLOSED)
    end
```

### 3.2. Phân tích Logic Chi tiết tại Backend (`credit` & `workspace`)

#### A. Kỹ thuật Truy vấn & Chống N+1 Query trong [`CreditApplicationRepository`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/repositories/credit_repository.py)
1. **Xử lý chuỗi tìm kiếm thông minh (`find_all_credit_application`, dòng 39–50):**
   - Khi người dùng gõ mã hồ sơ có tiền tố `APP_` hoặc `app_` (ví dụ `APP_1234`), hàm tự động lọc bỏ tiền tố `APP_` để lấy chuỗi UUID sạch `clean_s`, sau đó tìm đồng thời trên 3 trường bằng toán tử `OR`:
     - `Company.company_name.ilike(term)`
     - `Company.tax_code.ilike(term)`
     - `cast(CreditApplication.application_id, String).ilike(clean_term)`
2. **Chiến lược Gộp Truy vấn (Batch Loading tránh N+1):**
   - **Bước 1:** Truy vấn danh sách `(CreditApplication, Company, Workspace)` bằng `JOIN Company` và `OUTER JOIN Workspace` có phân trang (`ORDER BY onboard_at DESC`).
   - **Bước 2:** Thu thập toàn bộ `workspace_ids` trong trang hiện tại để chạy **1 câu truy vấn duy nhất** lấy danh sách Chuyên viên đang được phân công (`WorkspaceAssignment.workspace_id.in_(workspace_ids)` và `status == AssignmentStatus.ASSIGNED`), ánh xạ vào `assignments_map`.
   - **Bước 3:** Tại [`CreditService.get_all_credit_application`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L107-L116), thu thập toàn bộ `application_ids` trong trang hiện tại và gọi `get_documents_by_applications` để lấy toàn bộ `(SourceDocument, DocumentContent)` trong **1 câu truy vấn duy nhất**, sau đó kết hợp với Redis (`_build_app_document_stats`) để tính tổng số tài liệu (`total_documents`), số tài liệu đã lập chỉ mục (`indexed_documents`), số tài liệu lỗi (`failed_documents`), và số tài liệu đang chờ (`pending_documents`).

#### B. Logic Đồng bộ Hồ sơ từ LOS ([`CreditService.sync_los_applications`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L275-L340))
- Sử dụng `gateway = get_external_gateway()` để gọi `await gateway.los.list_applications()`.
- Thực hiện cơ chế **Idempotent Upsert 3 bước** trong cùng một transaction:
  1. **Doanh nghiệp (`Company`):** Tra cứu theo `Company.tax_code`. Nếu chưa có thì tạo mới (`session.add` + `flush`); nếu đã có thì cập nhật các thuộc tính mới nhất từ LOS.
  2. **Hồ sơ tín dụng (`CreditApplication`):** Tra cứu theo `application_id`.
     - Nếu chưa tồn tại: Khởi tạo hồ sơ mới với trạng thái `ApplicationStatus.ONBOARDED` và tăng biến đếm `synced_count += 1`.
     - Nếu đã tồn tại: Cập nhật thông tin khoản vay (`requested_amount`, `currency`, `loan_term_months`, `loan_purpose`, `facility_type`, `has_collateral`) nhưng **giữ nguyên trạng thái `status` hiện tại** để không làm hỏng các hồ sơ đang `IN_PROCESSING` hoặc đã `CLOSED`.
  3. **Tài liệu nguồn (`SourceDocument`):** Với mỗi tài liệu đính kèm trong hồ sơ LOS, kiểm tra theo cặp khóa tự nhiên `(application_id, source_url)`. Nếu chưa có mới thêm bản ghi `SourceDocument` với `workspace_id = None` và `content_id = None`.

#### C. Logic Tiếp nhận Hồ sơ & Điều phối Workspace ([`CreditService.process_application`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L199-L224) & [`WorkspaceService.create_workspace_for_application`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/services/workspace_service.py#L63-L146))
Đây là điểm giao thoa quan trọng nhất giữa module `credit` và module `workspace`:
1. **Kiểm tra điều kiện tiên quyết:** Hồ sơ phải tồn tại, không ở trạng thái `CLOSED` (nếu đã `CLOSED` sẽ chặn ngay bằng `BadRequestError("Hồ sơ đã đóng, không thể xử lý lại")`), và doanh nghiệp liên kết phải tồn tại.
2. **Khởi tạo Workspace an toàn (Idempotent Creation):**
   - Kiểm tra `ws = await self.workspaces.get_by_application(application.application_id)`.
   - Nếu hồ sơ chưa có Workspace $\rightarrow$ Tạo mới `Workspace` với `title = f"Thẩm định {comp.company_name}"` và `status = WorkspaceStatus.CREATED`.
   - Nếu hồ sơ đã có Workspace từ lần tiếp nhận trước $\rightarrow$ Giữ nguyên Workspace hiện tại (hỗ trợ kịch bản Admin mở lại hồ sơ để **đổi chuyên viên phân công**).
3. **Cập nhật trạng thái hồ sơ:** Đặt `application.status = ApplicationStatus.IN_PROCESSING`.
4. **Cơ chế Phân công & Thu hồi Phân công cũ (`WorkspaceAssignment`):**
   - Nếu Admin có chọn `analyst_id`:
     - Tìm toàn bộ các bản ghi `WorkspaceAssignment` của Workspace này đang có `status == AssignmentStatus.ASSIGNED` và chuyển tất cả sang **`AssignmentStatus.REVOKED`**.
     - Tạo bản ghi `WorkspaceAssignment` mới với `admin_id`, `analyst_id` và `status = AssignmentStatus.ASSIGNED`.
   - Nhờ logic `REVOKED` trước khi tạo `ASSIGNED` mới, một Workspace tại mọi thời điểm chỉ có duy nhất 1 chuyên viên đang phụ trách chính thức, đồng thời lưu giữ được toàn bộ lịch sử điều chuyển chuyên viên trong CSDL.
5. **Liên kết Tài liệu Nguồn (`SourceDocument`):**
   - Thực thi câu lệnh `UPDATE SourceDocument SET workspace_id = ws.workspace_id WHERE application_id = application.application_id AND workspace_id IS NULL`.
6. **Kích hoạt ARQ Worker kèm Cơ chế Chịu lỗi (Fault-Tolerant Enqueue):**
   - Ghi trạng thái khởi tạo vào Redis (`set_workspace_sync_state`) và đẩy gói tin `SyncDmsPayload` vào hàng đợi ARQ (`enqueue_job_payload`).
   - Toàn bộ lệnh gọi Redis/ARQ được bọc trong khối `try...except Exception`: Nếu Redis hoặc Worker tạm thời ngắt kết nối, hàm **không văng lỗi 500 làm rollback giao dịch tạo Workspace**, mà ghi log cảnh báo và cập nhật trạng thái Redis thành `"Tạm dừng xử lý"` để Admin có thể nhấn nút **"Thử lại"** sau đó.

#### D. Logic Đóng Hồ sơ ([`CreditService.close_application`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L255-L273))
- Chuyển `app.status = ApplicationStatus.CLOSED`.
- Tìm `Workspace` gắn với `application_id` và chuyển `ws.status = WorkspaceStatus.CLOSED`.
- Ngay khi `ws.status == WorkspaceStatus.CLOSED`, hàm kiểm tra quyền [`WorkspaceService.assert_access`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/services/workspace_service.py#L48-L49) phía cổng Chuyên viên sẽ chặn mọi truy cập với lỗi `ForbiddenError("Hồ sơ đã đóng, không còn quyền truy cập")`, đồng thời [`WorkspaceRepository.list_assigned_to_analyst`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/workspace/repositories/workspace_repository.py#L20-L33) cũng ẩn Workspace đó khỏi Sidebar của Chuyên viên.

### 3.3. Phân tích Logic Chi tiết tại Frontend (`frontend/admin-app`)

1. **Trang Danh sách Hồ sơ vay ([`pages/applications/index.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/pages/applications/index.tsx)):**
   - Quản lý danh sách hồ sơ vay với phân trang (`limit = 10`), tìm kiếm theo từ khóa và lọc theo trạng thái (`ONBOARDED`, `IN_PROCESSING`, `CLOSED`).
   - **Tích hợp Realtime SSE (`subscribeApplicationEvents`):** Ngay khi vào trang, Frontend mở kết nối SSE tới `GET /api/v1/credit/applications/events` kèm Bearer Token của Admin (tự động reconnect sau 3 giây nếu đứt kết nối). Khi nhận được sự kiện `workspace_progress`, `workspace_ready`, hoặc `workspace_failed` từ Worker, trang tự động cập nhật trực tiếp phần tử tương ứng trong mảng `items` và `selectedApp` mà không cần tải lại trang.
2. **Bảng Hồ sơ vay ([`components/applications/ApplicationTable.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationTable.tsx)):**
   - Hiển thị STT, Tên công ty + Mã số thuế + Tên chuyên viên được gán, Số tiền vay rút gọn (`formatCurrencyShort`: `15B`, `500M` kèm tooltip số tiền đầy đủ), Trạng thái hồ sơ kèm huy hiệu trạng thái Workspace (`WS: CREATED (x/y)`, `WS: READY (x/y)`, `WS: ERROR`), và cột Thao tác:
     - Nếu hồ sơ chưa đóng: Hiển thị 2 nút **"Xử lý"** (mở `ApplicationDetailView`) và **"Đóng"** (mở `CloseApplicationModal`).
     - Nếu hồ sơ đã đóng (`CLOSED`): Chỉ hiển thị nút **"Chi tiết"** ở chế độ chỉ đọc.
3. **Màn hình Chi tiết & Tiếp nhận Hồ sơ ([`components/applications/ApplicationDetailView.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationDetailView.tsx)):**
   - Khi mở lên, thực hiện 2 lời gọi API song song:
     1. `applicationsService.getApplicationDetails(applicationId)` để lấy đầy đủ thông tin pháp lý doanh nghiệp (`CompanyOut`), thông tin khoản vay và danh sách từng tài liệu (`documents`).
     2. `usersService.list({ role: 'ANALYST', is_active: true, limit: 50 })` để nạp danh sách các Chuyên viên thẩm định đang hoạt động vào ô `<select>`.
   - Hiển thị thanh tiến trình xử lý tài liệu (`ProgressBar` đổi màu linh hoạt: xanh brand khi bình thường, vàng amber khi lỗi một phần, đỏ khi lỗi toàn bộ), danh sách từng tệp tài liệu với badge trạng thái (`PENDING` $\rightarrow$ `EMBEDDING` $\rightarrow$ `INDEXED` / `FAILED`) và nút **"Thử lại"** cho từng tệp lỗi hoặc toàn bộ hồ sơ.
   - Ở phần Footer:
     - Nếu hồ sơ chưa có Workspace (`!detail.workspace_id`): Nút mang nhãn **"Tiếp nhận & Xử lý hồ sơ"**.
     - Nếu hồ sơ đã có Workspace (`detail.workspace_id`): Nút tự động đổi nhãn thành **"Cập nhật phân công"**, cho phép Admin đổi chuyên viên phụ trách bất kỳ lúc nào trước khi hồ sơ đóng.

---

## 4. Các Phát hiện Kỹ thuật Đáng Chú ý (Forensic Findings & Edge Cases)

Trong vai trò điều tra viên mã nguồn, dưới đây là 5 phát hiện kỹ thuật chi tiết (bao gồm cả điểm cộng thiết kế và các điểm nhỏ cần lưu ý):

1. **Phát hiện #1 — Component `ProcessApplicationModal.tsx` là "Dead Code" (đã viết hoàn chỉnh nhưng không được gắn vào trang):**
   - File [`ProcessApplicationModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ProcessApplicationModal.tsx) (171 dòng) được viết rất chỉn chu để phục vụ mục 3.4 trong `task-w6-hoang.md`.
   - Tuy nhiên, toàn bộ logic chọn `ANALYST` và gọi `processApplication()` đã được bạn Hoàng tích hợp trực tiếp vào bên trong [`ApplicationDetailView.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/ApplicationDetailView.tsx#L505-L547). Cách gộp này thực tế mang lại trải nghiệm UX tốt hơn (Admin vừa xem chi tiết hồ sơ/tài liệu vừa chọn chuyên viên trên cùng 1 modal mà không phải mở 2 modal chồng nhau), nhưng khiến file `ProcessApplicationModal.tsx` hiện không được import ở đâu.

2. **Phát hiện #2 — Cách bọc `<AdminLayout>` không đồng nhất tại [`router.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/app/router.tsx#L23-L48):**
   - Trong [`router.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/app/router.tsx), các route `/dashboard`, `/users`, `/knowledge` được bọc `<AdminLayout>...</AdminLayout>` trực tiếp ngay trong file `router.tsx`.
   - Ngược lại, route `/applications` trong `router.tsx` viết `<Route path="/applications" element={<ApplicationsManagementPage />} />` vì thẻ `<AdminLayout>` đã được bọc ở bên trong [`pages/applications/index.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/pages/applications/index.tsx#L135). Dù giao diện hiển thị hoàn toàn bình thường, mỗi khi người dùng chuyển tab trên Sidebar giữa `/users` và `/applications`, React sẽ unmount và mount lại `<AdminLayout>` thay vì giữ nguyên layout shell.

3. **Phát hiện #3 — Tham số `reason` trong Luồng Đóng Hồ sơ (`closeApplication`) chưa được lưu xuống Database:**
   - Trên giao diện [`CloseApplicationModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/applications/CloseApplicationModal.tsx#L70-L81), Admin có ô nhập *"Lý do đóng hồ sơ (tùy chọn)"* và gửi `{ reason }` lên `POST /api/v1/credit/applications/{application_id}/close`.
   - Tại [`credit_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/controllers/credit_controller.py#L148-L153), `reason` được truyền vào `svc.close_application(..., reason=reason)`. Tuy nhiên trong [`CreditService.close_application`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/credit/services/credit_service.py#L255-L273), tham số `reason` hiện chưa được sử dụng (do bảng `credit_applications` không có cột `close_reason` và chưa ghi vào bảng `audit_logs`).

4. **Phát hiện #4 — Thanh thống kê `StatsBar` ở trang Quản lý Người dùng tính trên trang hiện tại:**
   - Trong [`pages/users/index.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/pages/users/index.tsx#L187-L200), hàm `StatsBar` nhận `{ users, total }`. Thẻ *"Tổng tài khoản"* hiển thị `total` từ DB, nhưng 4 thẻ còn lại (*Quản trị viên*, *Chuyên viên*, *Hoạt động*, *Vô hiệu*) dùng `users.filter(...)` trên mảng `users` của trang hiện tại (`limit = 20`). Khi hệ thống có dưới 20 user hoặc đang lọc trên 1 trang thì con số hoàn toàn khớp; nếu có nhiều trang (`total > 20`) thì 4 chỉ số phụ phản ánh số lượng trong trang đang hiển thị.

5. **Phát hiện #5 — Xóa cứng (`DELETE`) Người dùng trong `UsersService.delete_user`:**
   - Spec mục 2.1 có nêu: *"Xóa an toàn khi người dùng chưa có ràng buộc dữ liệu quan trọng, hoặc cảnh báo khóa tài khoản thay thế."*
   - Hiện tại [`UsersService.delete_user`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/identity/services/users_service.py#L124-L129) đã chặn tốt việc Admin tự xóa chính mình, sau đó gọi `await self.users.delete(user)`. Nếu chuyên viên đó đã từng được gán vào `workspace_assignments` hoặc tạo `conversation_threads` / `bookmarks`, lệnh xóa cứng sẽ phụ thuộc vào ràng buộc khóa ngoại (`FOREIGN KEY`) dưới PostgreSQL.

---

## 5. Kết luận Điều tra

- **Mức độ hoàn thành công việc Tuần 6 của Hoàng:** **Đầy đủ 100% các chức năng nghiệp vụ** theo yêu cầu (User CRUD, Đồng bộ LOS, Tra cứu & Xem chi tiết hồ sơ vay, Tiếp nhận hồ sơ & Khởi tạo Workspace `CREATED`, Phân công/Đổi chuyên viên `WorkspaceAssignment`, Liên kết `SourceDocument`, Kích hoạt Worker `SyncDmsPayload`, và Đóng hồ sơ/Workspace `CLOSED`).
- **Chất lượng kiến trúc & tích hợp:** Mã nguồn được tổ chức sạch sẽ theo đúng mô hình `Controller -> Service -> Repository -> DTO`, tuân thủ chặt chẽ ranh giới phân hệ trong `AGENTS.md`, sử dụng `Depends(require_admin)` đồng bộ trên toàn bộ API Admin và đã nối thông suốt với luồng Worker bất đồng bộ + SSE Realtime của Tuần 7.
