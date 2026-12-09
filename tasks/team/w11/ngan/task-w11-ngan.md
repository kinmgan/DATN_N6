# Task W11 – Ngân: Trang thẩm định theo khối và OCR Hub

**Người làm:** Ngân (toàn bộ, không chia cho Hoàng)

Gồm hai phần, cùng nằm trong Workspace của chuyên viên (mục 1 của đặc tả trang thẩm định):
- **Phần A. Trang thẩm định theo khối** (thay trang Tổng quan).
- **Phần B. OCR Hub** (tab Tài liệu & OCR).

---

# Phần A. Trang thẩm định theo khối

**Đặc tả:** `note-local/plan/enhance/appraisal-page/appraisal-page-spec.md` (bản 3.2)
**Việc trước khi code:** `note-local/plan/enhance/appraisal-page/implementation-backlog.md`
**Kết quả thử trích xuất:** `note-local/plan/enhance/appraisal-page/extraction-probe-results.md`

## 1. Mục tiêu

Thay trang Tổng quan (Overview) bằng các **trang thẩm định**:
- Theo template do Admin quản lý: trang → section → field.
- Mỗi section là một **khối AI** (một lượt điều tra), xen với **khối người dùng** tự viết.
- Chuyên viên sinh lại section kèm chỉ dẫn, vô hiệu hóa field, soạn và lưu trang khi nhiều người cùng làm, xem lịch sử, làm mới khi có tài liệu mới.

## 2. Phạm vi

### In-scope

**Backend**
- Module mới `backend/app/modules/appraisal/`: models, repositories, services, controllers, dtos.
- Migration mới (số tiếp theo trong `backend/alembic/versions/`, hiện là `0009`):
  - 9 bảng `appraisal_*`;
  - trigger chỉ thêm dòng cho `appraisal_generations`, `appraisal_field_values`, `appraisal_page_versions`, `appraisal_block_events`;
  - xóa 3 bảng `overview_*` làm ở migration `0010` riêng (GĐ 5), sau khi trang thẩm định thay thế được Overview.
- Sinh section:
  - thêm trường `fields` (không bắt buộc) vào đầu ra agent trong `backend/app/modules/investigation/agent/parser.py` và `prompts.py`, chat không đổi;
  - chuyển mỗi ô thành evidence qua parser và verifier có sẵn;
  - ngân sách riêng cho từng lượt qua `stream_turn`.
- Worker và hook: thay `enqueue_overview_on_ready` trong `backend/app/workers/tasks/ingest_document.py` và `sync_dms.py` bằng hook của module `appraisal`.
- Gỡ module `backend/app/modules/overview/` và đăng ký router liên quan.
- Seed bộ template mặc định (Phụ lục A của đặc tả). Lệnh tạo trang cho hồ sơ đã `READY` từ trước.

**Frontend**
- `frontend/user-app`:
  - các trang thẩm định (TipTap, node khối AI chỉ đọc, xem nguồn, vô hiệu hóa, sinh lại, lưu có gộp, xử lý xung đột, lịch sử, in);
  - gỡ `pages/workspaces/overview.tsx`, `components/overview/*`, `hooks/useOverview.ts`, `services/overview.service.ts` và route liên quan.
- `frontend/admin-app`:
  - trang quản lý template thẩm định (nhân bản, kích hoạt, sửa page/section/field, xóa mềm);
  - gỡ `pages/overview-templates/*`, `components/overview-templates/*`, `services/overviewTemplatesService.ts`, mục sidebar và route.
- `frontend/shared-types`: types của trang thẩm định.

### Out-of-scope
- Không sửa bảng cũ nào (`evidences`, `citations`, `citation_references`, `interaction_turns`, `external_query_records`…).
- Không đổi hành vi chat. Phần `conversation` chỉ thêm tham số tùy chọn cho lượt sinh section (ngân sách, nguồn gọi). Ngoại lệ đã làm: `conversation_repository.py` / `resume_policy.py` (lượt sinh section không resume, không hiện trong danh sách), `workspace_service.assert_access(allow_closed=...)` (hồ sơ đóng vẫn đọc được trang thẩm định).
- OCR Hub nằm ở Phần B, không trộn vào module `appraisal`.
- Những việc đặc tả đã ghi "chưa làm ở bản đầu": nhãn "Số liệu mâu thuẫn" (mục 5), Admin đánh dấu thay đổi bắt buộc và đổi template cho hồ sơ (mục 2.7). Eval theo field bàn sau (mục 8).
- Không commit thư mục `mau tham dinh/` (có tài liệu nội bộ, cấm sao chép).

## 3. Giai đoạn

Mỗi giai đoạn backend kết thúc bằng `ruff check app tests` và `pytest`. Trước khi kết thúc lượt làm việc, kiểm tra `git status` / `git diff --stat`.

| GĐ | Nội dung | Xong khi |
|---|---|---|
| 1 | **CSDL:** models + migration 9 bảng, trigger chỉ thêm dòng, tự tạo field `COMMENTARY` cho mỗi section, xóa `overview_*` | Migration chạy lên/xuống được; test trigger chặn `UPDATE`/`DELETE` |
| 2 | **Template và seed:** service CRUD template (nhân bản, kích hoạt, xóa mềm); danh sách `source_key` (2.6a) và `formula_key` (2.6c) trong code; seed Phụ lục A | Seed tạo đủ 7 trang, 23 section; unit test kiểm tra ràng buộc `LIST`/`source_key` |
| 3 | **Sinh section:** đường code lấy `SYSTEM` trước turn; prompt theo field; `fields` có `citations`; mỗi ô thành evidence; chuẩn hóa và kiểm kiểu (2.6b); ghi `appraisal_generations` / `appraisal_field_values`; ngân sách riêng; checkpoint; hook khi `READY` | Sinh được một section `PERIOD` thật trên hồ sơ golden DHC; integration test với LLM giả |
| 4 | **Đọc trang và nhãn:** API mở trang (trạng thái và nhãn suy ra lúc đọc, hệ số tính lúc đọc, "Đã cũ", "Template đã đổi") | Unit test cho từng nhãn và từng `formula_key` |
| 5 | **API chuyên viên:** lưu trang có gộp ba bản (`hidden`, `conflict`), sinh lại kèm chỉ dẫn (qua cổng phạm vi), vô hiệu hóa/bật lại, lịch sử, làm mới; hồ sơ đóng thì chỉ đọc | Test gộp cho đủ 5 tình huống ở mục 3.8; test phân quyền (`get_current_user`, chỉ chuyên viên được phân công) |
| 6 | **user-app:** TipTap + node khối AI, xem nguồn khi rê chuột, menu khối AI, xử lý xung đột, lịch sử, in; gỡ Overview | Chạy được kịch bản demo mục 7 với 2 tài khoản |
| 7 | **admin-app:** quản lý template (`require_admin`); gỡ Overview | Thêm field → trang chuyên viên hiện "Template đã đổi" |
| 8 | **Kiểm chứng:** chạy lại `evals/tools/extraction_probe.py` trên đường sinh section thật (số evidence mỗi section, thời gian); sinh sẵn hồ sơ demo | Ghi kết quả vào `extraction-probe-results.md` |

## 4. Rủi ro cần theo dõi

- Mỗi section có thể sinh 20–40 evidence: kiểm tra parser, verifier, giới hạn ngữ cảnh ở GĐ 3. Nếu quá tải thì giảm số field mỗi section.
- TipTap là dependency mới của user-app.
- Sinh sẵn hồ sơ demo mất khoảng 25–65 phút (20 section có AI).
- Migration `0007` (phiên bản hóa chunk) và `0008` (`ocr_summary`) thuộc Phần B đang làm dở. Migration của Phần A lấy số sau đó; kiểm tra lại trước GĐ 1.

---

# Phần B. OCR Hub

**Đặc tả:** `note-local/plan/enhance/OCRHub/ocr-hub-spec.md` (bản 1.1, quyết định đã chốt ở mục 11)
**Kế hoạch triển khai:** `note-local/plan/enhance/OCRHub/implementation-plan.md`
**Việc làm trước (phiên bản hóa chunk):** `note-local/plan/enhance/OCRHub/reingest-versioning-report.md`

## 1. Mục tiêu

Chuyên viên thấy hệ thống đã đọc tài liệu như thế nào: trạng thái và chất lượng OCR, trang nào cần kiểm tra, xem song song bản gốc với văn bản trích xuất, tìm kiếm trong hồ sơ rồi nhảy đúng trang. Áp dụng cho cả tài liệu hồ sơ và văn bản quy định nội bộ.

## 2. Phạm vi

### In-scope
Theo mục 6 của đặc tả OCR Hub:
- **Pipeline:** `infrastructure/document_processing/ocr.py`, `modules/knowledge/services/ingestion_service.py`, `core/config.py`, `.env.example`.
- **CSDL:** cột `document_contents.ocr_summary` (migration `0008`), `docs/schema.sql`; phiên bản hóa chunk (migration `0007`).
- **Script** bổ sung dữ liệu OCR cho tài liệu cũ trong `backend/scripts/`.
- **API:** `modules/workspace/{controllers,services,dtos}` (thêm `ocr_summary` vào danh sách, endpoint đọc một trang OCR).
- **Frontend:** `frontend/shared-types`; ở user-app: `services/workspace.service.ts`, `WorkspaceDocumentsTab.tsx`, `PhysicalDocumentViewer.tsx`, `WorkspaceSidePanel.tsx` và component dựng khối, bảng OCR.

### Out-of-scope
Theo mục 1 của đặc tả OCR Hub: sửa tay văn bản OCR; chuyên viên tự tải lên hoặc OCR lại; đổi mô hình OCR, cách cắt chunk, mô hình embedding; sửa admin-app; phát hiện trang lộn ngược 180° (để sau).

## 3. Giai đoạn

Theo `implementation-plan.md`:

| Phase | Nội dung | Xong khi |
|---|---|---|
| 0 | Phiên bản hóa chunk (migration `0007`), chunk đã trích dẫn không bị xóa | Test `test_reingest_versioning.py` qua |
| 1 | Pipeline OCR ghi góc xoay, điểm trang, lý do "Cần kiểm tra" | Unit test mục 8 của đặc tả |
| 2 | Lưu JSON theo trang, cột `ocr_summary` (migration `0008`) | Migration chạy lên/xuống được |
| 3 | Script bổ sung dữ liệu cho tài liệu cũ | Tài liệu cũ có dữ liệu mới, không đụng chunk |
| 4 | API backend | Test không xem được tài liệu của workspace khác; JSON `1.0`; chưa có JSON |
| 5 | Giao diện danh sách tài liệu (nhãn chất lượng, "Cần kiểm tra") | `npm run build`, `npm run lint` của user-app |
| 6 | Xem song song trong panel | Kiểm tay: bảng ô gộp, trang xoay, tài liệu nhiều trang, tài liệu lỗi |
| 7 | Nối tìm kiếm, bấm kết quả mở đúng trang | Chạy kịch bản demo mục 10 của đặc tả |
| 8 | Hiệu chỉnh ngưỡng (0.80 / 0.10) trên bản scan thật, dữ liệu demo | Sẵn sàng demo |

Song song phase 1–4: chuẩn bị 3–5 bản scan thật (trang xoay ngang, bảng BCTC, bản mờ, PDF chữ gốc).

---

# Thứ tự giữa hai phần

- Phần B đang làm (đã có thay đổi ở pipeline OCR, migration `0007`, `0008`). Làm xong và commit Phần B phase 0–2 trước khi bắt đầu GĐ 1 của Phần A, để số migration không lẫn.
- Hai phần chỉ dùng chung `WorkspaceSidePanel` / layout Workspace ở user-app: khi làm GĐ 6 của Phần A, kiểm tra không phá chế độ xem song song của Phần B.
