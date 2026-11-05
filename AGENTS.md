# Repository Agent Guidelines & Workflow Rules

Tài liệu này là quy tắc làm việc bắt buộc cho tất cả các AI Coding Agents (Antigravity, Cursor, Claude Code, Gemini CLI,...) hoạt động trong repository `DATN_N6`.

Mọi Agent trước khi thực thi công việc phải tuân thủ nghiêm ngặt các nguyên tắc dưới đây.

---

## 1. Nguyên tắc Khởi đầu: Task-First & Scope Reading

Mỗi khi bắt đầu một phiên làm việc hoặc nhận yêu cầu phát triển tính năng mới:
1. **Bắt buộc đọc tài liệu nhiệm vụ:**
   - Tra cứu và đọc kỹ file task tương ứng của lập trình viên trong thư mục `tasks/<tên_dev>/<tuần>/` (Ví dụ: `tasks/hoang/w6/task-w6-hoang.md`).
2. **Xác định ranh giới (In-Scope vs. Out-of-Scope):**
   - **In-Scope:** Chỉ chỉnh sửa, tạo mới các file và module thuộc danh sách được giao trong tài liệu task.
   - **Out-of-Scope:** Tuyệt đối không can thiệp, không tự ý refactor, và không tạo các component mock/placeholder ở các module của thành viên khác.
3. **Lập kế hoạch & Xác nhận trước khi sửa (Plan-First & Confirmation):**
   - Trước khi sửa code, Agent phải tóm tắt:
     - Mục tiêu cần làm.
     - Danh sách file dự kiến sẽ tạo mới / chỉnh sửa.
   - Xác nhận với lập trình viên rằng phạm vi đó là chính xác trước khi thực hiện các thay đổi lớn.

---

## 2. Ranh giới Phân hệ Kiến trúc (Architectural Boundaries)

Dự án được phân chia thành 2 phân hệ rõ ràng:

### 2.1. Phân hệ Quản trị viên (Admin Portal)
- **Frontend (`frontend/admin-app`):**
  - Quản lý người dùng: `pages/users/*`, `components/users/*`, `services/usersService.ts`.
  - Quản lý hồ sơ cấp tín dụng: `pages/applications/*`, `components/applications/*`, `services/applicationsService.ts`.
  - Phối hợp layout và router tại `admin-app/src/app/router.tsx` và `components/layout/AdminSidebar.tsx`.
- **Backend Admin:**
  - `backend/app/modules/identity/`: Các API User CRUD cho Admin (`users_controller.py`, `users_service.py`, `dtos/users.py`).
  - `backend/app/modules/credit/`: Quản lý hồ sơ vay, đóng hồ sơ, đồng bộ LOS, xử lý tiếp nhận hồ sơ (`credit_controller.py`, `credit_service.py`, `credit_repository.py`, `dtos/credit.py`).
- **Tương tác với `workspace`:**
  - **Được phép:** Gọi `WorkspaceService` để điều phối vòng đời hồ sơ: khởi tạo Workspace (`CREATED`), gán chuyên viên thẩm định (`WorkspaceAssignment`), liên kết tài liệu nguồn `SourceDocument`, kích hoạt worker bóc tách tài liệu (`SyncDmsPayload`), và đóng Workspace (`CLOSED`) khi đóng hồ sơ vay.
  - **VÙNG CẤM TUYỆT ĐỐI:** Không can thiệp vào `frontend/user-app`. Không tạo hoặc ghi đè các API truy vấn của Chuyên viên (`GET /api/v1/workspaces`, threads, bookmarks).

### 2.2. Phân hệ Chuyên viên Thẩm định (Analyst / User Portal)
- **Frontend (`frontend/user-app`):**
  - Màn hình làm việc, danh sách Workspace của chuyên viên, giao diện hội thoại (`ConversationView`), đánh dấu (`BookmarkModal`), chat prompt, layout chuyên viên (`UserWorkspaceLayout`, `WorkspaceSidebar`).
- **Backend Analyst:**
  - Module `conversation`: Quản lý hội thoại, threads, tin nhắn, bookmarks, streaming SSE.
  - Module `workspace`: Các API đọc danh sách Workspace được phân công cho chuyên viên (`GET /api/v1/workspaces`), thông tin chi tiết Workspace phục vụ màn hình thẩm định.
  - Module `identity/auth`: Đăng nhập, thông tin phiên làm việc (`/auth/me`), đổi mật khẩu, refresh token.

---

## 3. Tiêu chuẩn Kỹ thuật & Bảo mật (Code Standards)

1. **Tuyệt đối không bypass Authentication:**
   - Hệ thống đã có cơ chế xác thực JWT và phân quyền hoàn chỉnh trong `backend/app/api/deps.py`.
   - Cấm viết các hàm tạm thời bypass xác thực (như `_get_fallback_admin`, hardcode dummy user, bỏ qua token) trong code chính thức.
   - Luôn sử dụng đúng dependencies:
     - Quyền Admin: `admin: User = Depends(require_admin)`
     - Quyền User/Chuyên viên: `user: User = Depends(get_current_user)`
2. **Kiểm tra chất lượng mã nguồn (Linter & Type Check):**
   - Với Backend: Chạy `ruff check app tests` và `pytest` sau khi hoàn thành công việc để đảm bảo không có lỗi cú pháp hoặc hồi quy (regression).
   - Với Frontend: Đảm bảo code TypeScript tuân thủ strict types, không dùng `any` bừa bãi và dùng chung types từ `frontend/shared-types`.
3. **Kiểm tra ranh giới Git (Sanity Check trước khi kết thúc lượt làm việc):**
   - Agent phải luôn tự kiểm tra lại `git status` hoặc `git diff --stat` trước khi hoàn tất nhiệm vụ.
   - Nếu phát hiện file lạ nằm ngoài phạm vi nhiệm vụ bị thay đổi hoặc tạo mới, phải hoàn tác (revert) hoặc dọn dẹp ngay lập tức.

