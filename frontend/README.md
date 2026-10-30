# Frontend (React + TypeScript)

Chỗ dành cho web client. Khởi tạo, ví dụ:

```bash
cd frontend && npm create vite@latest . -- --template react-ts && npm install
```

- Gọi API qua `/api/v1` (Nginx gateway proxy sang backend; SSE tại `POST /api/v1/workspaces/{id}/threads/{id}/ask`).
- Dev: Vite proxy `/api` → `http://localhost:8000`.
- Bật trong docker: `docker compose --profile frontend up` (hoặc `make up-all`). `Dockerfile` build tĩnh rồi phục vụ bằng nginx.
