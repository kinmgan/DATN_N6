# Kế hoạch & Đặc tả Công việc Tuần 8 (Week 8 Task Specification)
**Phân hệ:** Quản lý Kho Tri Thức (Knowledge Management CRUD, Versioning & Semantic Search) & Nâng cấp Toàn diện Pipeline Bóc tách Tài liệu (OCR / Layout / Table Parser / Chunker / Embedder) — Nhánh `dev/hoang`  
**Người thực hiện:** Nguyễn Đắc Hoàng (`NguyenDacHoang08`)  
**Commit thực thi tiêu biểu:**
- `f6bb98a` *(10/11/2026)*: `feat(backend): enhance OCR pipeline and decouple async DMS document ingestion`
- `a8fd120` *(17/11/2026)*: `feat: implement knowledge management module with OCR pipeline and admin UI components`

**Mục tiêu trọng tâm Tuần 8:** Xây dựng hoàn chỉnh phân hệ **Quản lý Kho Tri Thức (Knowledge Base)** trên cả Backend (`backend/app/modules/knowledge/`) và Admin Frontend (`frontend/admin-app/src/pages/knowledge/`, `components/knowledge/`), đồng thời nâng cấp sâu tầng **Xử lý & Bóc tách Tài liệu (`backend/app/infrastructure/document_processing/`)** từ trích xuất OCR lai (Hybrid Text-Layer + PaddleOCR 3.x), chuẩn hóa hệ tọa độ, nhận diện cấu trúc bảng báo cáo tài chính, phân mảnh văn bản bảo toàn ngữ cảnh tiếng Việt cho đến nhúng vector 1024 chiều phục vụ truy hồi ngữ nghĩa.

---

## 1. Phạm vi Công việc & Ranh giới Tuần 8 (Scope & Boundaries)

### 1.1. Trong phạm vi (In-Scope)
1. **Nâng cấp Tầng Bóc tách Tài liệu (`backend/app/infrastructure/document_processing/`):**
   - **Kiến trúc OCR Lai (`ocr.py`):** Kết hợp `PyMuPDF` (trích xuất trực tiếp text layer) và `PaddleOCR` (`PP-OCRv5`, ngôn ngữ `vi`), kèm bộ lọc nhiễu chữ ký số CA / con dấu đỏ tiếng Việt và cơ chế hủy tác vụ giữa chừng (`Cooperative Cancellation`).
   - **Chuẩn hóa Hệ tọa độ & Ngữ cảnh Pháp lý (`layout.py`):** Quy đổi tọa độ pixel ảnh về hệ Point (1/72 inch) và tọa độ chuẩn hóa `bbox_norm` `[0..1]`; gom đoạn văn thông minh theo cấu trúc văn bản pháp lý/tín dụng tiếng Việt (`Điều`, `Khoản`, `Mục`, `Chương`).
   - **Trích xuất Cấu trúc Bảng (`table_parser.py`):** Trích xuất bảng từ cả PDF Text Layer (`page.find_tables()`) và các dòng OCR (`detect_tables_from_lines`), xuất ra định dạng **Markdown Table** cho LLM và lưu cấu trúc cell + tọa độ vào `ocr/{content_id}.json`.
   - **Phân mảnh Văn bản & Bảng (`chunker.py`):** Cắt đoạn theo ranh giới khoảng trắng tiếng Việt (`max_chars = 1200`, `overlap = 150`), tách bảng thành chunk riêng và tự động lặp lại dòng tiêu đề cột (Header) khi bảng dài phải chia làm nhiều chunk.
   - **Nhúng Vector Chuẩn hóa (`embedder.py`):** Gọi OpenAI-compatible Embedding API theo batch, hỗ trợ cắt Matryoshka về đúng `1024` chiều và chuẩn hóa độ dài L2 (`_truncate_and_normalize`).
2. **Backend Phân hệ Kho Tri Thức (`backend/app/modules/knowledge/`):**
   - Hoàn thiện mô hình 3 lớp `Controller -> Service -> Repository` cho 4 nhóm nghiệp vụ:
     - Quản lý Danh mục (`Categories` CRUD & ràng buộc chống xóa danh mục đang chứa tài liệu).
     - Quản lý Tài liệu Pháp lý / Quy định nội bộ (`Documents` CRUD, upload file multipart tối đa 25 MB, khử trùng lặp SHA-256 qua `ContentService.store_file`).
     - Quản lý Phiên bản Tài liệu (`Versions` CRUD, tự động đánh số `v1, v2, ...`, kiểm tra hiệu lực `expiry_date >= effective_date`, kích hoạt `retry-ingest` cho từng phiên bản lỗi).
     - Tìm kiếm Ngữ nghĩa (`Semantic Search` qua HNSW Cosine distance trên các phiên bản mới nhất đang còn hiệu lực).
3. **Giao diện Quản trị Kho Tri Thức (`frontend/admin-app`):**
   - Xây dựng trang `/knowledge` (`src/pages/knowledge/index.tsx`), tầng gọi API (`src/services/knowledgeService.ts`) và bộ 6 component chuyên biệt trong `src/components/knowledge/*` (`KnowledgeFilterBar`, `KnowledgeDocumentTable`, `CategoryManagerModal`, `UploadDocumentModal`, `EditDocumentModal`, `DeleteKnowledgeModal`, `DocumentDetailModal`).

### 1.2. Ngoài phạm vi Tuần 8 (Out-of-Scope)
- **Tuyệt đối không can thiệp vào `frontend/user-app`** của nhánh Chuyên viên Thẩm định.
- **Không can thiệp vào module `conversation` và `investigation`** (vòng lặp ReAct Agent và hệ thống công cụ điều tra của nhánh Chuyên viên).

---

## 2. Chi tiết Các Hạng mục Kỹ thuật & Nghiệp vụ

### 2.1. Nâng cấp Tầng Bóc tách Tài liệu (`backend/app/infrastructure/document_processing/`)

1. **Kiến trúc OCR Lai (Hybrid Text-Layer + PaddleOCR 3.x) tại [`ocr.py`](file:///c:/Users/ngant/DATN_N6/backend/app/infrastructure/document_processing/ocr.py):**
   - **Với file PDF (`PdfEngine`):** Đọc từng trang bằng `PyMuPDF`. Trang nào có sẵn text layer ($\ge 20$ ký tự thực sau khi lọc bỏ chữ ký số/con dấu) thì trích xuất trực tiếp từ text layer; trang nào là ảnh scan (thiếu chữ) thì tự động render ra ảnh RGB ở `200 DPI` (giới hạn cạnh dài tối đa `4000px`) và đưa qua `PaddleOcrModel` (`PP-OCRv5`, ngôn ngữ `vi`, khóa `threading.Lock` an toàn).
   - **Bộ lọc nhiễu Chữ ký số CA & Con dấu tiếng Việt (`_is_ca_signature_text`, `_is_companion_seal_box`, `_is_narrow_seal_block`, `_clean_ocr_text`):**
     - Tự động nhận diện và loại bỏ các khung chữ ký điện tử (`Digitally signed`, `Ký bởi:`, `Chữ ký số`, `OID.0.9.2342`, `adbe.pkcs7`) và các khung con dấu đỏ nằm cạnh chữ ký số.
     - Đặc biệt: Nếu một trang PDF scan chỉ có mỗi chữ ký số là text layer (nội dung thật là ảnh scan), bộ lọc sẽ loại bỏ chữ ký số để số ký tự xuống $< 20$, từ đó kích hoạt OCR quét toàn bộ nội dung trang scan thay vì bỏ sót trang.
     - Hàm `_clean_ocr_text` tự động lọc bỏ các ký tự CJK (chữ Hán/Nhật do PaddleOCR nhận nhầm nét gạch/con dấu tròn tiếng Việt).
   - **Hỗ trợ Hủy Tác vụ Giữa Chừng (Cooperative Cancellation):**
     - `PdfEngine` và `ImageEngine` chạy trích xuất đồng bộ trong `asyncio.to_thread` kèm một `threading.Event` (`cancel_event`). Nếu ARQ Worker timeout hoặc hủy task (`asyncio.CancelledError`), `cancel_event.set()` được bật để vòng lặp trang trong thread dừng ngay ở trang tiếp theo (`raise OcrCancelledError`), không chạy ngầm tốn CPU.

2. **Chuẩn hóa Hệ Tọa Độ & Gom Đoạn Văn theo Ngữ Cảnh Pháp Lý tại [`layout.py`](file:///c:/Users/ngant/DATN_N6/backend/app/infrastructure/document_processing/layout.py):**
   - Mọi bounding box từ OCR (đơn vị pixel ảnh) đều được quy đổi ngược về **hệ tọa độ Point (1/72 inch) của trang gốc** qua `scale_box` và chuẩn hóa thêm `bbox_norm = [x0/w, y0/h, x1/w, y1/h]` trong đoạn `[0..1]` để Frontend highlight không phụ thuộc DPI.
   - Hàm `group_lines_into_paragraphs` nhận diện regex đầu mục văn bản pháp lý/tín dụng tiếng Việt (`Điều \d+`, `Khoản \d+`, `Mục \d+`, `Chương \d+`, `I.`, `1.`, `a)`) để chủ động ngắt thành đoạn văn mới, không gộp dính các điều khoản vào nhau.

3. **Trích xuất Cấu trúc Bảng (Báo cáo tài chính / Phụ lục) tại [`table_parser.py`](file:///c:/Users/ngant/DATN_N6/backend/app/infrastructure/document_processing/table_parser.py):**
   - **Từ PDF Text Layer (`extract_pdf_tables`):** Dùng `page.find_tables()` của PyMuPDF, đọc lại text từng ô theo `clip=cbox`, và tự động loại bỏ các cột rỗng ảo (do đường kẻ dọc dày 1-2pt tạo ra).
   - **Từ Dòng OCR (`detect_tables_from_lines`):** Thuật toán heuristic gom hàng theo độ chồng lấn trục $Y$, gom dải cột (`_column_bands`) theo độ chồng lấn trục $X$; khi có $\ge 3$ hàng liên tiếp và đa số hàng có $\ge 2$ cột thì dựng thành `TableData`.
   - Mọi bảng đều được xuất ra **Markdown Table** (`to_markdown`) để LLM dễ đọc, đồng thời lưu cấu trúc từng cell + tọa độ vào `ocr/{content_id}.json`.

4. **Chunking Bảo toàn Ngữ cảnh Bảng & Từ Tiếng Việt tại [`chunker.py`](file:///c:/Users/ngant/DATN_N6/backend/app/infrastructure/document_processing/chunker.py):**
   - Khối văn bản thường: gom các đoạn liên tiếp trong cùng 1 trang tới `max_chars = 1200` (overlap `150` ký tự), luôn cắt tại khoảng trắng gần nhất để không làm đứt âm tiết tiếng Việt.
   - Khối bảng (`block_type == "table"`): luôn tách thành chunk riêng. Nếu bảng quá dài vượt `max_chars`, hàm `_chunk_table` cắt bảng theo từng nhóm hàng (`rows`) và **tự động lặp lại dòng Header (`| Col 1 | Col 2 |`) ở đầu mỗi chunk** để bất kỳ chunk nào được truy hồi cũng giữ nguyên tên cột.

5. **Embedding Tự động Cắt & Chuẩn hóa Vector (Matryoshka Truncation & L2 Normalization) tại [`embedder.py`](file:///c:/Users/ngant/DATN_N6/backend/app/infrastructure/document_processing/embedder.py):**
   - Gọi OpenAI-compatible API theo từng batch (`embedding_batch_size`).
   - Nếu model trả về vector có số chiều lớn hơn `self.dim` (1024 chiều theo cột `vector(1024)` trong DB), hàm `_truncate_and_normalize` tự động cắt lấy 1024 chiều đầu và chuẩn hóa lại độ dài vector về 1 (L2 norm) để tìm kiếm khoảng cách Cosine chính xác.

---

### 2.2. Backend Phân hệ Kho Tri Thức (`backend/app/modules/knowledge/`)

Xây dựng đầy đủ 3 lớp Controller - Service - Repository tại [`knowledge_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/knowledge/controllers/knowledge_controller.py), [`knowledge_service.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/knowledge/services/knowledge_service.py), và [`knowledge_repository.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/knowledge/repositories/knowledge_repository.py):

| Nhóm chức năng | Các API Endpoint đã triển khai | Logic nghiệp vụ & Ràng buộc đáng chú ý |
| :--- | :--- | :--- |
| **1. Quản lý Danh mục (`Categories`)** | - `GET /api/v1/knowledge/categories`<br>- `POST /api/v1/knowledge/categories` *(Admin)*<br>- `PATCH /api/v1/knowledge/categories/{id}` *(Admin)*<br>- `DELETE /api/v1/knowledge/categories/{id}` *(Admin)* | - Liệt kê danh mục kèm số lượng tài liệu (`document_count`) qua `OUTER JOIN` + `GROUP BY`.<br>- Kiểm tra trùng tên danh mục không phân biệt hoa thường (`func.lower`).<br>- **Chặn xóa danh mục đang có tài liệu:** Nếu `doc_count > 0`, ném `ConflictError (409)` yêu cầu chuyển hoặc xóa tài liệu trước. |
| **2. Quản lý Tài liệu (`Documents`)** | - `GET /api/v1/knowledge/documents`<br>- `GET /api/v1/knowledge/documents/{doc_id}`<br>- `POST /api/v1/knowledge/documents` *(Admin, Multipart)*<br>- `PATCH /api/v1/knowledge/documents/{doc_id}` *(Admin)*<br>- `DELETE /api/v1/knowledge/documents/{doc_id}` *(Admin)* | - Truy vấn danh sách dùng subquery `ver_stats` để luôn lấy **phiên bản mới nhất (`max_ver`)** kèm tổng số phiên bản (`version_count`), hỗ trợ lọc theo `category_id`, `status`, `search` (tiêu đề), và `active_only` (còn hiệu lực tại ngày hiện tại).<br>- Kiểm tra kích thước upload tối đa **25 MB**, chuẩn hóa MIME type cho PDF, Ảnh (`PNG/JPEG/TIFF/BMP/WEBP`) và Văn bản (`TXT/MD/CSV`).<br>- Kiểm tra `expiry_date >= effective_date`.<br>- Lưu file qua `ContentService.store_file` (chống trùng SHA-256), tạo `KnowledgeDocument` + `KnowledgeDocumentVersion(version_number=1)`, commit DB rồi mới `enqueue_ingest` nếu là nội dung mới (`created_content=True`). |
| **3. Quản lý Phiên bản (`Versions`) & Retry Ingest** | - `POST /api/v1/knowledge/documents/{doc_id}/versions` *(Admin)*<br>- `PATCH /api/v1/knowledge/versions/{version_id}` *(Admin)*<br>- `DELETE /api/v1/knowledge/versions/{version_id}` *(Admin)*<br>- `POST /api/v1/knowledge/versions/{version_id}/retry-ingest` *(Admin)* | - Tự động tăng `version_number = max(version_number) + 1`.<br>- **Chặn xóa phiên bản duy nhất:** Nếu tài liệu chỉ còn `<= 1` phiên bản, `delete_version` ném `ConflictError` hướng dẫn xóa cả tài liệu.<br>- **Retry Ingest cho từng phiên bản:** `prepare_retry_ingest` kiểm tra nếu phiên bản chưa `INDEXED` thì chuyển `DocumentContent.status` về `PENDING`, commit và đẩy `enqueue_ingest(content_id, force=True)`. |
| **4. Tìm kiếm Ngữ nghĩa (`Semantic Search`)** | - `GET /api/v1/knowledge/search?q=...&category_id=...&active_only=true&top_k=8` | - Khi `active_only=True`: Chỉ tìm vector (khoảng cách Cosine qua index HNSW) trên tập `content_id` thuộc **phiên bản mới nhất (`max_ver`)**, đã **`INDEXED`**, và đang nằm trong khoảng `[effective_date, expiry_date]`. |

---

### 2.3. Giao diện Quản trị Kho Tri Thức (`frontend/admin-app/src/pages/knowledge/` & `components/knowledge/`)

Xây dựng trọn bộ trang `/knowledge` trên Admin Portal gồm 1 trang chính, 1 service và 6 component chuyên biệt:
1. **[`services/knowledgeService.ts`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/services/knowledgeService.ts):** Ánh xạ 1-1 toàn bộ 13 endpoints của `knowledge_controller.py` (hỗ trợ `FormData` upload file và helper `getApiErrorMessage` bóc thông báo lỗi tiếng Việt từ cấu trúc `{ error: { message } }` của Backend).
2. **[`pages/knowledge/index.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/pages/knowledge/index.tsx):** Trang quản lý chính với thanh công cụ, bộ lọc, bảng dữ liệu, phân trang và điều phối 5 hộp thoại (Modal).
3. **[`KnowledgeFilterBar.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/KnowledgeFilterBar.tsx) & [`KnowledgeDocumentTable.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/KnowledgeDocumentTable.tsx):** Bộ lọc theo từ khóa, danh mục, trạng thái xử lý (`INDEXED`, `PENDING`, `TEXT_EXTRACTED`, `FAILED`), checkbox "Đang hiệu lực"; bảng hiển thị rõ phiên bản mới nhất `vN (M bản)`, khoảng ngày hiệu lực, dung lượng KB và badge màu trạng thái.
4. **[`CategoryManagerModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/CategoryManagerModal.tsx):** Quản lý CRUD danh mục trực tiếp trong modal (thêm mới, sửa tên inline, xóa danh mục có hiển thị số lượng tài liệu).
5. **[`UploadDocumentModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/UploadDocumentModal.tsx), [`EditDocumentModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/EditDocumentModal.tsx), [`DeleteKnowledgeModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/DeleteKnowledgeModal.tsx):** Các modal tải lên tài liệu mới (v1), chuyển danh mục và xác nhận xóa tài liệu.
6. **[`DocumentDetailModal.tsx`](file:///c:/Users/ngant/DATN_N6/frontend/admin-app/src/components/knowledge/DocumentDetailModal.tsx):** Xem lịch sử toàn bộ phiên bản (`v1`, `v2`, ...) của một tài liệu, tải lên phiên bản mới, sửa thông tin/ngày hiệu lực của từng phiên bản, xóa phiên bản cũ, và có nút **Thử lại xử lý (`RotateCw`)** ngay trên các phiên bản có trạng thái `FAILED`.

---

## 3. Kiểm Tra Tuân Thủ Quy Tắc Dự Án & Điểm Lưu Ý (`AGENTS.md`)

1. **Tuân thủ Ranh giới Phân hệ (Architectural Boundaries):**
   - Toàn bộ thay đổi nằm gọn trong `backend/app/infrastructure/document_processing/`, `backend/app/modules/knowledge/` và `frontend/admin-app/src/{pages,components,services}/knowledge*`.
   - Hoàn toàn không can thiệp vào `frontend/user-app` hay các module `conversation` / `investigation` của nhánh Chuyên viên Thẩm định.
2. **Tuân thủ Bảo mật & Xác thực (Authentication & Authorization):**
   - Toàn bộ các endpoint ghi/sửa/xóa/retry trong [`knowledge_controller.py`](file:///c:/Users/ngant/DATN_N6/backend/app/modules/knowledge/controllers/knowledge_controller.py) đều bắt buộc sử dụng dependency `Depends(require_admin)`.
3. **Điểm lưu ý khi vận hành (Cập nhật trạng thái xử lý trên `/knowledge`):**
   - Khác với trang Hồ sơ vay (`/applications`) có kết nối SSE tự động cập nhật thanh tiến trình, trang Quản lý Kho tri thức (`/knowledge`) hiện sử dụng cơ chế làm mới qua REST API. Khi Admin vừa upload văn bản pháp lý mới lên Kho tri thức, trạng thái hiển thị ban đầu là `PENDING` (Đang chờ xử lý); Admin có thể bấm nút **Làm mới (`RefreshCw`)** hoặc mở lại `DocumentDetailModal` sau vài giây để thấy trạng thái chuyển sang `INDEXED`.
