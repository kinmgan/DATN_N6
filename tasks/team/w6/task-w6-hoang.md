# Kế hoạch & Đặc tả Công việc Tuần 6 (Week 6 Task Specification)
**Phân hệ:** Quản trị viên (Admin Portal) — Nhánh `dev/hoang`  
**Mục tiêu chính:** Xây dựng phân hệ Quản lý Người dùng (User CRUD) và Quản lý / Tiếp nhận Hồ sơ Cấp tín dụng (Credit Applications Management) phía Admin.

---

## 1. Ranh giới Phân công & Nguyên tắc Phối hợp (Collaboration Boundaries)

Để việc phát triển song song giữa nhánh Quản trị viên (Admin) và nhánh Chuyên viên (Analyst / User Portal) diễn ra thuận lợi, không gây xung đột Git (merge conflict) hay giẫm chân lên nghiệp vụ của nhau:

### 1.1. Phân định theo Ứng dụng Frontend
- **`frontend/admin-app` (Trọng tâm của Hoàng):**
  - Phụ trách toàn bộ các trang và component thuộc nghiệp vụ Quản trị:
    - Quản lý người dùng: `src/pages/users/*`, `src/components/users/*`, `src/services/usersService.ts`.
    - Quản lý hồ sơ vay: `src/pages/applications/*`, `src/components/applications/*`, `src/services/applicationsService.ts`.
    - Phối hợp cập nhật menu điều hướng tại `src/components/layout/AdminSidebar.tsx` và `src/app/router.tsx`.
- **`frontend/user-app` (Khu vực của Chuyên viên Thẩm định — Out-of-scope của Hoàng):**
  - Đây là portal độc lập dành riêng cho Chuyên viên Thẩm định (`ANALYST`) thực hiện tra cứu hồ sơ và hỏi đáp trợ lý AI.
  - **Không can thiệp vào `user-app`** (không tạo/sửa layout, sidebar, conversation hay trang workspaces bên này) để tránh xung đột mã nguồn.

### 1.2. Phân định tại Backend
| Phân hệ / Module | Phạm vi Hoàng phụ trách | Phạm vi phối hợp / Dùng chung | Điểm cần lưu ý |
| :--- | :--- | :--- | :--- |
| **`identity`** | - API User CRUD cho Admin (`users_controller.py`)<br>- Nghiệp vụ tài khoản (`users_service.py`)<br>- DTOs quản lý user (`dtos/users.py`) | - Đã có sẵn module Auth (`auth_controller.py`, `auth_service.py`, `dtos/auth.py`). | Dùng `require_admin` từ `app.api.deps` để bảo vệ các endpoint quản trị. |
| **`credit`** | - Quản lý hồ sơ vay (`credit_controller.py`)<br>- Xử lý tiếp nhận hồ sơ (`processApplication`)<br>- Đóng hồ sơ, đồng bộ LOS (`credit_service.py`, `credit_repository.py`)<br>- DTOs hồ sơ (`dtos/credit.py`) | | Module nghiệp vụ độc lập, Hoàng làm chủ 100%. |
| **`workspace`** | - **Có can thiệp:** Gọi `WorkspaceService` để khởi tạo Workspace (`status=CREATED`), gán chuyên viên (`WorkspaceAssignment`), liên kết tài liệu `SourceDocument` và kích hoạt Worker (`SyncDmsPayload`) khi tiếp nhận hồ sơ vay.<br>- Cập nhật trạng thái Workspace sang `CLOSED` khi đóng hồ sơ. | - **Nhánh Chuyên viên phụ trách:** Các API truy vấn danh sách Workspace của chuyên viên (`GET /workspaces`), lịch sử hội thoại (`threads`), đánh dấu (`bookmarks`). | **Không viết đè** các endpoint đọc dữ liệu của chuyên viên (`GET /api/v1/workspaces`). Chỉ tập trung vào tầng Service điều phối vòng đời của Workspace gắn với Hồ sơ vay. |

### 1.3. Nguyên tắc Xác thực & Bảo mật (Authentication Standard)
- Hệ thống đã hoàn thiện cơ chế xác thực JWT và bảo vệ route qua Dependency Injection.
- **Tuyệt đối không sử dụng giải pháp tạm (fallback / mock user bypass token)** như `_get_fallback_admin` hay tự `select(User).limit(1)` trong các controller chính thức.
- Mọi API Admin bắt buộc dùng:
  ```python
  from app.api.deps import require_admin
  from app.modules.identity.models import User

  @router.post(...)
  async def admin_action(..., admin: User = Depends(require_admin)):
      ...
  ```

---

## 2. Chi tiết Nghiệp vụ 1: Quản lý Người dùng (User CRUD - Phía Admin)

### 2.1. Yêu cầu Nghiệp vụ
Cung cấp khả năng quản trị tài khoản cho Quản trị viên hệ thống (Admin):
1. **Xem danh sách người dùng:** Phân trang (`offset`, `limit`), lọc theo Vai trò (`ADMIN`, `ANALYST`) và trạng thái (`is_active`), tìm kiếm theo `username` hoặc `email`.
2. **Tạo người dùng mới:** Nhập tên đăng nhập, email, họ tên, vai trò và mật khẩu ban đầu (mã hóa bcrypt an toàn).
3. **Cập nhật thông tin:** Cho phép đổi email, họ tên, vai trò, kích hoạt hoặc khóa tài khoản (`is_active`).
4. **Xóa người dùng:** Xóa an toàn khi người dùng chưa có ràng buộc dữ liệu quan trọng, hoặc cảnh báo khóa tài khoản thay thế.
5. **Reset mật khẩu:** Cấp lại mật khẩu mới cho chuyên viên/quản trị viên khi có yêu cầu.

### 2.2. Danh sách API Backend (`/api/v1/users`)
- `GET /api/v1/users`: Danh sách người dùng có phân trang và bộ lọc.
- `POST /api/v1/users`: Tạo tài khoản người dùng mới (`201 Created`).
- `GET /api/v1/users/{user_id}`: Chi tiết một tài khoản.
- `PUT /api/v1/users/{user_id}`: Cập nhật thông tin tài khoản.
- `DELETE /api/v1/users/{user_id}`: Xóa tài khoản (`204 No Content`).
- `POST /api/v1/users/{user_id}/reset-password`: Đặt lại mật khẩu.

### 2.3. Giao diện Frontend (`frontend/admin-app`)
- **Trang `/users`:**
  - Bảng danh sách `UserTable` hiển thị: Tên đăng nhập, Email, Vai trò (Badge màu phân biệt Admin/Analyst), Trạng thái hoạt động, Ngày tạo.
  - Thanh công cụ `UserFilterBar`: Ô tìm kiếm, bộ lọc vai trò, nút "Thêm người dùng".
  - Các hộp thoại (Modal):
    - `CreateUserModal`: Form thêm mới tài khoản kèm validation client.
    - `EditUserModal`: Form chỉnh sửa thông tin tài khoản.
    - `DeleteUserModal`: Hộp thoại xác nhận trước khi xóa.
    - `ResetPasswordModal`: Hộp thoại đặt mật khẩu mới cho user.

---

## 3. Chi tiết Nghiệp vụ 2: Tiếp nhận & Quản lý Hồ sơ Cấp tín dụng (Credit Applications)

### 3.1. Yêu cầu Nghiệp vụ
Quản trị viên theo dõi toàn bộ các hồ sơ vay vốn được đẩy từ hệ thống LOS hoặc đồng bộ thủ công, sau đó tiến hành thẩm định bước đầu và tiếp nhận hồ sơ:
1. **Tra cứu hồ sơ vay:** Tìm kiếm theo Mã hồ sơ, Tên doanh nghiệp, Mã số thuế; lọc theo trạng thái (`RECEIVED`, `IN_PROCESSING`, `APPROVED`, `REJECTED`, `CLOSED`).
2. **Xem chi tiết hồ sơ:** Hiển thị thông tin pháp lý doanh nghiệp, khoản vay đề xuất, thời hạn, mục đích vay, danh mục tài liệu đính kèm từ LOS.
3. **Đồng bộ thủ công từ LOS (`sync-los`):** Kéo các hồ sơ mới từ Core Banking / LOS giả lập về hệ thống.
4. **Tiếp nhận hồ sơ (`processApplication` — Trọng tâm liên kết Workspace):**
   - Chuyển trạng thái hồ sơ sang `IN_PROCESSING`.
   - Khởi tạo Không gian làm việc thẩm định (`Workspace`) với trạng thái ban đầu là `CREATED`.
   - Phân công một Chuyên viên thẩm định (`ANALYST`) phụ trách hồ sơ qua bản ghi `WorkspaceAssignment` (`status = ASSIGNED`).
   - Liên kết các tài liệu nguồn `SourceDocument` thuộc hồ sơ vào `Workspace`.
   - Đẩy tác vụ nền qua ARQ Worker (`SyncDmsPayload`) để bóc tách tài liệu và chuyển Workspace sang trạng thái sẵn sàng (`READY`).
5. **Đóng hồ sơ (`closeApplication`):**
   - Đóng hồ sơ vay khi hoàn tất quy trình hoặc hủy bỏ (`status = CLOSED`).
   - Cập nhật trạng thái `Workspace` sang `CLOSED` (ngăn chặn mọi truy cập thẩm định tiếp theo theo chuẩn NFR-002).

### 3.2. Danh sách API Backend (`/api/v1/credit`)
- `GET /api/v1/credit/applications`: Lấy danh sách hồ sơ vay có tìm kiếm, lọc và phân trang.
- `GET /api/v1/credit/applications/{application_id}`: Xem chi tiết hồ sơ, công ty và danh mục tài liệu.
- `POST /api/v1/credit/applications/sync-los`: Kích hoạt đồng bộ hồ sơ từ LOS.
- `POST /api/v1/credit/applications/{application_id}/process`: Tiếp nhận hồ sơ, chọn chuyên viên phân công và tạo workspace.
- `POST /api/v1/credit/applications/{application_id}/close`: Đóng hồ sơ vay và khóa workspace.

### 3.3. Tương tác chuẩn giữa `CreditService` và `WorkspaceService`
Khi thực hiện `process_application`, tầng Service điều phối như sau:
```python
# Gọi sang WorkspaceService để quản lý thực thể Workspace
workspace, status = await self.workspace_service.create_workspace_for_application(
    application=app,
    title=f"Thẩm định {company.company_name} - {app.application_id}",
    admin_id=admin_user.user_id,
    analyst_id=analyst_id,
)
```

### 3.4. Giao diện Frontend (`frontend/admin-app`)
- **Trang `/applications`:**
  - Danh sách hồ sơ `ApplicationTable`: Mã hồ sơ, Tên doanh nghiệp, MST, Số tiền vay đề xuất, Trạng thái hồ sơ, Workspace liên kết, Chuyên viên được phân công.
  - `ApplicationFilterBar`: Tìm kiếm từ khóa, lọc theo trạng thái.
  - `ApplicationDetailView`: Màn hình xem chi tiết hồ sơ toàn diện.
  - `ProcessApplicationModal`: Hộp thoại tiếp nhận hồ sơ vay, cho phép Admin chọn Chuyên viên Thẩm định từ danh sách `ANALYST` để phân công phụ trách.
  - `CloseApplicationModal`: Hộp thoại xác nhận đóng hồ sơ và nhập lý do đóng.

---

## 4. Tổng kết Tình trạng Tích hợp Sau Đợt Merge

1. **Những phần đã tích hợp tốt:**
   - Toàn bộ nghiệp vụ CRUD Người dùng và Quản lý Hồ sơ vay bên `admin-app` đã hoạt động mượt mà.
   - Luồng `processApplication` tạo Workspace và gán chuyên viên đã chạy đúng logic nghiệp vụ của hệ thống.
   - Giao diện Admin đã được chuẩn hóa design tokens đồng bộ tại `index.css`.

2. **Những phần đã được tinh chỉnh & dọn dẹp sau merge:**
   - Đã gỡ bỏ code thử nghiệm/placeholder lấn sân sang `user-app` và các endpoint trùng lặp trong `workspace_controller.py`.
   - Thống nhất cơ chế bảo mật xác thực: Admin sử dụng `require_admin` bảo vệ toàn diện các endpoint quản trị.

---
*Tài liệu này đóng vai trò kim chỉ nam phân định trách nhiệm công việc cho nhánh Quản trị viên (dev/hoang), đảm bảo sự phối hợp nhịp nhàng, liền mạch giữa các thành viên trong dự án.*

