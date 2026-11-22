# Kế hoạch & Đặc tả Công việc Tuần 6 (Week 6 Task Specification)
**Phân hệ:** Xác thực Toàn Hệ thống (Auth) & Cổng Chuyên viên Thẩm định (Analyst / User Portal) — Nhánh `dev/ngan`  
**Mục tiêu chính:** Xây dựng luồng Xác thực & Bảo vệ Route trên Backend và cả 2 cổng Frontend (`user-app`, `admin-app`), thiết kế bố cục Không gian Thẩm định (`Workspace Overview` & `Sidebar`) và hiện thực hóa luồng Khởi tạo Hội thoại & Lượt Hỏi Đáp (`Conversation Thread & Interaction Turn` với phản hồi mô phỏng).

---

## 1. Ranh giới Phân công & Nguyên tắc Phối hợp (Collaboration Boundaries)

Để phát triển song song với nhánh Quản trị viên (`dev/hoang`) mà không xảy ra xung đột mã nguồn (merge conflict) hay chồng chéo nghiệp vụ:

### 1.1. Phân định theo Ứng dụng Frontend
- **`frontend/user-app` (Trọng tâm của Ngân — Cổng Chuyên viên `ANALYST`, Port `5173`):**
  - Phụ trách toàn bộ giao diện, luồng xác thực, quản lý trạng thái và nghiệp vụ phía Chuyên viên Thẩm định:
    - Xác thực & Route Guard: `src/lib/api-client.ts`, `src/services/auth.service.ts`, `src/stores/auth.store.ts`, `src/components/auth/ProtectedRoute.tsx`, `src/pages/login/index.tsx`.
    - Bố cục & Không gian thẩm định (Workspace): `src/components/layout/UserWorkspaceLayout.tsx`, `src/components/workspace/WorkspaceSidebar.tsx`, `src/components/workspace/ChatPromptBox.tsx`, `src/pages/workspaces/index.tsx`, `src/pages/workspaces/workspace.tsx`, `src/services/workspace.service.ts`, `src/stores/workspace.store.ts`.
    - Hội thoại thẩm định (Conversation Thread & Turn): `src/pages/workspaces/thread.tsx`, `src/components/conversation/ThreadHeader.tsx`, `src/components/conversation/TurnMessageList.tsx`, `src/services/conversation.service.ts`, `src/stores/conversation.store.ts`.
- **`frontend/admin-app` (Phối hợp phần Auth & Design Tokens — Cổng Quản trị `ADMIN`, Port `5174`):**
  - **Phạm vi Ngân phụ trách:** Hạ tầng đăng nhập và bảo vệ route cho cổng Admin (`src/lib/api-client.ts`, `src/services/auth.service.ts`, `src/stores/auth.store.ts`, `src/components/auth/ProtectedRoute.tsx`, `src/pages/login/index.tsx`) và chuẩn hóa hệ thống Design Tokens (`@theme` trong `src/index.css`).
  - **Out-of-scope của Ngân (Khu vực của Hoàng):** Các trang nghiệp vụ quản trị người dùng (`pages/users/*`, `components/users/*`) và quản lý hồ sơ cấp tín dụng (`pages/applications/*`, `components/applications/*`).
- **`frontend/shared-types` (Dùng chung):**
  - Khai báo và đồng bộ 1-1 với DTO Backend cho các phân hệ phụ trách: `auth.ts`, `workspace.ts`, `conversation.ts`, `enums.ts`, `index.ts`.

### 1.2. Phân định tại Backend
| Phân hệ / Module | Phạm vi Ngân phụ trách | Phạm vi Hoàng phụ trách / Phối hợp | Điểm cần lưu ý |
| :--- | :--- | :--- | :--- |
| **`identity` (Auth)** | - API Đăng nhập, Thông tin phiên, Đổi mật khẩu (`auth_controller.py`)<br>- Nghiệp vụ xác thực JWT & mật khẩu (`auth_service.py`)<br>- DTOs xác thực (`dtos/auth.py`)<br>- Dependencies phân quyền (`app/api/deps.py`) | - Hoàng phụ trách nhánh User CRUD cho Admin (`users_controller.py`, `users_service.py`, `dtos/users.py`). | Tách biệt hoàn toàn file `auth_*` và `users_*` trong cùng module `identity`. |
| **`workspace` (Read-only cho Analyst)** | - API lấy danh sách Workspace được phân công cho chuyên viên (`GET /api/v1/workspaces`) và chi tiết Workspace (`GET /api/v1/workspaces/{id}`)<br>- Truy vấn Semi-Join chống trùng lặp bản ghi phân công (`workspace_repository.py`, `workspace_service.py`, `workspace_controller.py`) | - Hoàng gọi `WorkspaceService` từ `CreditService` để khởi tạo Workspace (`CREATED`), gán chuyên viên (`ASSIGNED`), liên kết `SourceDocument` và đóng Workspace (`CLOSED`). | Ngân phụ trách các endpoint đọc dữ liệu của Chuyên viên (`require_analyst`, `require_workspace_access`). |
| **`conversation` (Thread, Turn & Bookmark)** | - Toàn bộ module `conversation` (`dtos/conversation.py`, `conversation_repository.py`, `conversation_service.py`, `conversation_controller.py`)<br>- API đọc danh sách Threads & Bookmarks cấp Workspace<br>- API khởi tạo Thread, xem chi tiết Thread và gửi lượt hỏi đáp (`InteractionTurn` với phản hồi mô phỏng). | - Độc lập, không chồng chéo với nhánh Admin. | Chưa can thiệp logic RAG/LLM hay Investigation Graph ở tuần 6 (sử dụng Mock Answer chuẩn hóa). |

---

## 2. Chi tiết Nghiệp vụ 1: Phân hệ Xác thực & Phân quyền (Authentication — Backend & 2 Cổng Frontend)

### 2.1. Yêu cầu Nghiệp vụ & Bảo mật
1. **Xác thực tập trung & Kiểm tra trạng thái tài khoản:**
   - Hỗ trợ đăng nhập bằng `username` (tự động `.strip()` khoảng trắng) và `password`, chống timing-attack khi kiểm tra `bcrypt`, phát hành JWT kèm `sub` (`user_id`) và `role`.
   - Kiểm tra chặt chẽ `user.is_active == True` cả khi đăng nhập lẫn ở mọi request đi qua `authenticate_token()`. Nếu tài khoản bị Admin khóa giữa chừng, token hiện tại bị từ chối ngay với `401 Unauthorized`.
2. **Đổi mật khẩu cá nhân:** Cho phép người dùng đã đăng nhập tự đổi mật khẩu (`POST /api/v1/auth/change-password`) sau khi xác minh mật khẩu hiện tại.
3. **Cách ly phiên làm việc giữa 2 cổng Frontend (FR-001):**
   - **Cổng Chuyên viên (`user-app`, `:5173`):** Lưu token tại key `'access_token'`, chỉ cho phép `role === 'ANALYST'`. Nếu tài khoản `ADMIN` đăng nhập vào sẽ bị chặn ngay và báo *"Tài khoản Quản trị viên vui lòng đăng nhập tại cổng Admin Portal"*.
   - **Cổng Quản trị (`admin-app`, `:5174`):** Lưu token tại key `'admin_access_token'`, chỉ cho phép `role === 'ADMIN'`. Nếu tài khoản `ANALYST` đăng nhập vào sẽ bị chặn ngay và báo *"Tài khoản Chuyên viên không có quyền truy cập cổng Quản trị"*.
   - Nhờ tách biệt key trong `localStorage`, có thể mở song song 2 tab Admin và Analyst trên cùng trình duyệt mà không ghi đè phiên của nhau.

### 2.2. Danh sách API Backend (`/api/v1/auth`)
- `POST /api/v1/auth/login`: Xác thực thông tin đăng nhập, trả về `TokenResponse` (`access_token`, `token_type`, `user`).
- `GET /api/v1/auth/me`: Khôi phục thông tin phiên làm việc hiện tại (`UserOut`).
- `POST /api/v1/auth/change-password`: Đổi mật khẩu cá nhân (`204 No Content`).

### 2.3. Giao diện & Hạ tầng Frontend (`user-app` & `admin-app`)
- **HTTP Client (`src/lib/api-client.ts`):** Request Interceptor tự động đính kèm Bearer Token; Response Interceptor bắt lỗi `401` để tự động dọn token hết hạn/bị khóa; hàm tiện ích `getErrorMessage()` trích xuất thông báo lỗi chuẩn từ Backend.
- **Zustand Auth Store (`src/stores/auth.store.ts`):** Quản lý `user`, `token`, `isInitialized`, `isLoading` cùng các action `login()`, `hydrate()` (tự động kiểm tra `/auth/me` khi F5 trang) và `logout()`.
- **Route Guards (`src/components/auth/ProtectedRoute.tsx`):**
  - `ProtectedRoute`: Chặn truy cập trái phép, hiển thị trạng thái chờ khi đang `hydrate()`, tự động chuyển hướng về `/login` kèm `state.from`.
  - `GuestRoute`: Chuyển hướng người dùng đã đăng nhập khỏi trang `/login` về trang chính (`/workspaces` hoặc `/dashboard`).
- **Trang Đăng nhập (`src/pages/login/index.tsx`) & Hệ thống Design Tokens (`src/index.css`):**
  - Giao diện Split-screen 1/2 màn hình hiện đại, hỗ trợ ẩn/hiện mật khẩu, hiển thị cảnh báo lỗi từ API.
  - Thiết lập hệ thống biến màu và font chữ tập trung bằng Tailwind v4 `@theme` tại `src/index.css` cho cả 2 ứng dụng.

---

## 3. Chi tiết Nghiệp vụ 2: Không gian Thẩm định phía Chuyên viên (Workspace Overview & Layout)

### 3.1. Yêu cầu Nghiệp vụ
1. **Hiển thị danh sách Workspace được phân công:**
   - Chỉ hiển thị các Workspace mà chuyên viên đang có phân công hiệu lực (`workspace_assignments.status = 'ASSIGNED'`) và chưa đóng (`workspaces.status != 'CLOSED'`).
   - Sử dụng truy vấn **Semi-Join** (`Workspace.workspace_id.in_(select(...))`) ở tầng Repository để chống nhân bản bản ghi khi một chuyên viên có lịch sử được phân công lại nhiều lần trên cùng một Workspace.
2. **Bắt buộc chọn Workspace trước khi hội thoại:**
   - Tại màn hình `/workspaces` (chưa chọn Workspace), khung nhập câu hỏi ở giữa màn hình bị khóa (`disabled`) kèm hướng dẫn chọn một Không gian thẩm định ở thanh bên trái.
3. **Trải nghiệm điều hướng trên Sidebar trái (`WorkspaceSidebar`):**
   - Hỗ trợ đóng/mở linh hoạt (`w-72` $\leftrightarrow$ `w-0`).
   - Khi di chuột (hover) lên một Workspace, hiển thị duy nhất nút icon **"Tạo cuộc trò chuyện mới"** (`SquarePen`).
   - Khi chọn một Workspace, tự động xổ xuống (Accordion) danh sách các luồng hội thoại (`threads`) thuộc Workspace đó ngay bên dưới tên Workspace.
4. **Màn hình Tổng quan Workspace (`/workspaces/:workspaceId`):**
   - Hiển thị tiêu đề Workspace, trạng thái (`CREATED` / `READY` / `CLOSED`), ô nhập câu hỏi mới đã mở khóa (`autoFocus`) và 2 tab chuyển đổi:
     - **Tab 1 — `Cuộc trò chuyện`:** Danh sách các `ConversationThread` sắp xếp theo thời gian cập nhật mới nhất (`updated_at DESC`).
     - **Tab 2 — `Đánh dấu`:** Danh sách các lượt trao đổi đã được chuyên viên lưu dấu trang (`WorkspaceBookmarkOut`) kèm câu hỏi, câu trả lời rút gọn, ghi chú (`note`) và tên cuộc trò chuyện gốc.

### 3.2. Danh sách API Backend
- `GET /api/v1/workspaces`: Danh sách Workspace được phân công cho `ANALYST` hiện tại (`Depends(require_analyst)`).
- `GET /api/v1/workspaces/{workspace_id}`: Thông tin chi tiết một Workspace (`Depends(require_workspace_access)`).
- `GET /api/v1/workspaces/{workspace_id}/threads`: Danh sách các cuộc trò chuyện trong Workspace (`list[ThreadOut]`).
- `GET /api/v1/workspaces/{workspace_id}/bookmarks`: Danh sách các mục đánh dấu của chuyên viên trong Workspace (`list[WorkspaceBookmarkOut]`).

### 3.3. Giao diện & State Store (`frontend/user-app`)
- **State Store (`src/stores/workspace.store.ts`):** Quản lý `workspaces`, cache `threadsByWorkspace`, `bookmarksByWorkspace`, trạng thái đóng/mở Sidebar và hàm `reset()` dọn sạch dữ liệu khi đăng xuất.
- **Components & Pages:**
  - `src/components/layout/UserWorkspaceLayout.tsx`: App Shell cố định Sidebar bên trái và `<Outlet />` bên phải (không bị mount lại Sidebar khi chuyển trang).
  - `src/components/workspace/WorkspaceSidebar.tsx`: Thanh điều hướng Workspace, danh sách Thread con xổ xuống và Footer thông tin tài khoản + nút Đăng xuất.
  - `src/components/workspace/ChatPromptBox.tsx`: Khung nhập câu hỏi dùng chung hỗ trợ chế độ khóa (`disabled`), đang gửi (`isSubmitting`) và tự động focus.
  - `src/pages/workspaces/index.tsx` & `src/pages/workspaces/workspace.tsx`: Màn hình chào mừng và màn hình Workspace Overview.

---

## 4. Chi tiết Nghiệp vụ 3: Luồng Khởi tạo Hội thoại & Lưu Lượt Hỏi Đáp (Thread & Interaction Turn)

### 4.1. Yêu cầu Nghiệp vụ
1. **Khởi tạo cuộc trò chuyện nguyên tử (Atomic Thread + First Turn Creation):**
   - Khi chuyên viên nhập câu hỏi đầu tiên tại màn hình Workspace Overview (`/workspaces/:workspaceId`) và nhấn gửi:
     - Tự động trích xuất tiêu đề cuộc trò chuyện từ câu hỏi đầu tiên (`initial_query[:80]`) nếu không truyền `title`.
     - Khởi tạo bản ghi `ConversationThread` và lượt hỏi đáp đầu tiên `InteractionTurn` trong cùng một transaction.
     - Đẩy cuộc trò chuyện vừa tạo lên đầu danh sách ở Sidebar trái và điều hướng mượt mà sang màn hình hội thoại chi tiết (`/workspaces/:workspaceId/threads/:threadId`) không gây nháy khung tải trang (Zero-Flicker Hydration).
2. **Tiếp tục hỏi đáp trong cuộc trò chuyện (`create_turn`):**
   - Chuyên viên gửi các câu hỏi tiếp theo tại thanh nhập cố định dưới đáy màn hình hội thoại.
   - Hệ thống kiểm tra chống lỗ hổng IDOR (`get_by_id_and_workspace(thread_id, workspace_id)`), lưu `InteractionTurn` mới và cập nhật `updated_at` của `ConversationThread` (`touch`) để đưa Thread lên đầu danh sách Sidebar.
3. **Chính sách Phản hồi Mô phỏng (Mock AI Response trong Tuần 6):**
   - Sử dụng hàm `generate_mock_turn_answer(query)` trả về phản hồi mô phỏng có định dạng Markdown chuẩn và đặt trạng thái `TurnStatus.COMPLETED` để hoàn thiện toàn trình luồng dữ liệu và giao diện trước khi ghép nối RAG / Investigation Agent ở các tuần tiếp theo.

### 4.2. Danh sách API Backend (`/api/v1/workspaces/{workspace_id}/threads`)
- `POST /api/v1/workspaces/{workspace_id}/threads`: Tạo Thread mới (hỗ trợ kèm `initial_query` để tạo luôn Turn đầu tiên), trả về `201 Created` (`ThreadDetailOut`).
- `GET /api/v1/workspaces/{workspace_id}/threads/{thread_id}`: Lấy chi tiết Thread kèm toàn bộ danh sách `turns` sắp xếp tăng dần theo `created_at` (`ThreadDetailOut`).
- `POST /api/v1/workspaces/{workspace_id}/threads/{thread_id}/turns`: Gửi câu hỏi mới trong Thread, trả về `201 Created` (`TurnOut`).

### 4.3. Giao diện & Trải nghiệm Hội thoại (`frontend/user-app`)
- **State Store (`src/stores/conversation.store.ts`):**
  - Quản lý `currentThread`, tách biệt lỗi tải trang (`threadError`) với lỗi gửi tin nhắn (`sendTurnError`) để không làm mất lịch sử chat trên màn hình khi mạng chập chờn.
  - Đồng bộ tức thời với `useWorkspaceStore` thông qua action `upsertWorkspaceThread(workspaceId, thread)`.
- **Components & Pages:**
  - `src/pages/workspaces/thread.tsx`: Trang hội thoại chi tiết `/workspaces/:workspaceId/threads/:threadId` với bố cục 3 tầng chuẩn ứng dụng Chat, hỗ trợ đồng bộ Sidebar khi F5 / vào thẳng qua Deep-link.
  - `src/components/conversation/ThreadHeader.tsx`: Header cố định hiển thị nút quay lại Workspace Overview, tiêu đề Thread, số lượt trao đổi và huy hiệu trạng thái.
  - `src/components/conversation/TurnMessageList.tsx`: Hiển thị danh sách bong bóng hỏi (Chuyên viên - căn phải) & đáp (Trợ lý AI - căn trái), tích hợp **Optimistic UI** (`pendingQuery`), tự động cuộn (`scrollIntoView`) và bộ **Pure React Markdown Parser** an toàn XSS.

---

## 5. Tổng kết Tình trạng Kiểm thử & Tích hợp Sau Đợt Merge

1. **Kiểm thử Tự động Backend (`ruff` & `pytest`):**
   - Vượt qua 100% kiểm tra cú pháp `ruff check` (0 errors, 0 warnings).
   - Bổ sung đầy đủ Unit Tests (`tests/unit/test_core.py`, `tests/unit/test_conversation.py`) và Integration Tests trên PostgreSQL (`tests/integration/test_api.py`) cho toàn bộ kịch bản Auth, phân quyền Workspace, chống trùng lặp Semi-Join, Threads, Turns và Bookmarks.
2. **Kiểm tra Chất lượng Frontend (`eslint`, `tsc -b`, `vite build`):**
   - Cả 2 ứng dụng `frontend/user-app` và `frontend/admin-app` đều vượt qua `npm run lint` và `npm run build` với 0 lỗi TypeScript/ESLint.
3. **Tình trạng Tích hợp với nhánh Quản trị viên (`dev/hoang`):**
   - Đã hợp nhất (merge) thành công với nhánh `dev/hoang`, giải quyết triệt để xung đột tại module `workspace` và dọn dẹp các file dư thừa.
   - Luồng liên kết xuyên suốt từ lúc Admin tiếp nhận hồ sơ vay & phân công chuyên viên (`dev/hoang`) $\rightarrow$ Chuyên viên đăng nhập vào `user-app`, thấy Workspace được giao và thực hiện tạo luồng hội thoại thẩm định (`dev/ngan`) đã hoạt động đồng bộ, liền mạch.

---
*Tài liệu này tổng hợp đầy đủ phạm vi công việc và kiến trúc đã triển khai của nhánh Chuyên viên & Xác thực (`dev/ngan`) trong Tuần 6, đối xứng với tài liệu `task-w6-hoang.md` của nhánh Quản trị viên.*

