# Kiến trúc Frontend (`DATN_N6`)

Thư mục `frontend/` được thiết kế gồm 2 ứng dụng React + TypeScript + Vite + Tailwind CSS v4 hoàn toàn độc lập (`user-app` và `admin-app`), kèm thư mục `shared-types/` chứa các hằng số kiểu (`enums`) chung của toàn hệ thống:

```text
frontend/
├── shared-types/           # Chứa các Enum trạng thái hệ thống dùng chung cho cả 2 app (0% runtime dependency)
├── user-app/               # Cổng Chuyên viên Thẩm định (ANALYST) — Chạy ở cổng 5173
└── admin-app/              # Cổng Quản trị Hệ thống (ADMIN)      — Chạy ở cổng 5174
```

---

## 1. Bắt đầu nhanh (Dành cho thành viên mới pull code về)

Tại thư mục gốc của dự án (`DATN_N6/`):

```bash
# Cài đặt toàn bộ thư viện cho cả 2 app theo đúng lockfile:
make fe-install

# Chạy giao diện User Portal (http://localhost:5173):
make run-user

# Chạy giao diện Admin Portal (http://localhost:5174):
make run-admin
```

*(Nếu trên Windows không dùng `make`, mở terminal tại `frontend/user-app` hoặc `frontend/admin-app` rồi chạy `npm ci` và `npm run dev`).*

---

## 2. Quy ước tổ chức thư mục bên trong `src/`

Mỗi ứng dụng (`user-app` và `admin-app`) đều tuân theo cấu trúc trực quan:

```text
src/
├── app/
│   └── router.tsx          # Bản đồ nối đường dẫn URL với file trong src/pages/
│
├── pages/                  # [1] VỎ TRANG (Ánh xạ 1-1 với đường dẫn URL, giữ mỏng gọn)
│   ├── login/index.tsx
│   └── ...
│
├── components/             # [2] TẤT CẢ CÁC MẢNH GIAO DIỆN TÁCH NHỎ
│   ├── ui/                 # Các phần tử UI cơ bản dùng chung (Button, Modal, Input, Badge...)
│   ├── layout/             # Khung bố cục (Sidebar, Header...)
│   └── <tên-nghiệp-vụ>/    # Các thành phần con tách ra từ trang dài (workspace, conversation, credit...)
│
├── services/               # [3] TẤT CẢ CÁC HÀM GỌI API XUỐNG BACKEND
│   └── *.service.ts        # Sử dụng apiClient từ @/lib/api-client
│
├── types/                  # [4] KIỂU DỮ LIỆU THEO CHỨC NĂNG CỦA RIÊNG APP NÀY
│   └── *.types.ts          # Request, Response, ViewModel, Form state phục vụ chức năng của từng màn hình
│
├── hooks/                  # Custom React hooks
├── stores/                 # Quản lý state toàn cục (Zustand)
└── lib/
    └── api-client.ts       # Cấu hình Axios (/api/v1 + tự động đính kèm Bearer Token)
```

### Quy tắc 4 dòng khi code:
1. **Thêm màn hình (URL) mới** $\rightarrow$ Tạo file trong `src/pages/` và khai báo `<Route>` vào `src/app/router.tsx`.
2. **Màn hình dài cần tách nhỏ các khối giao diện** $\rightarrow$ Đặt vào `src/components/<tên-nghiệp-vụ>/` (hoặc `src/components/ui/` nếu là nút/bảng dùng chung toàn app).
3. **Viết hàm gọi API xuống Backend** $\rightarrow$ Đặt vào `src/services/<tên-nghiệp-vụ>.service.ts`.
4. **Định nghĩa `type` / `interface` cho chức năng** $\rightarrow$ Đặt vào `src/types/<tên-chức-năng>.types.ts` của riêng app đang làm (còn các Enum trạng thái cố định toàn hệ thống thì lấy từ `import type { ... } from '@shared/index'`).
