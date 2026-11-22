# Kế hoạch & Đặc tả Đánh giá Thực nghiệm Tuần 9 (Week 9 Evaluation Task — Hoàng)
**Phân hệ:** Đánh giá Thực nghiệm Tầng 1 — Bóc tách Tài liệu Lai (Hybrid PDF + PaddleOCR 3.x), Lọc nhiễu Chữ ký số CA / Con dấu & Tái tạo Cấu trúc Bảng Markdown — Nhánh `dev/hoang`  
**Người thực hiện:** Nguyễn Đắc Hoàng (`NguyenDacHoang08`)  
**Căn cứ kế hoạch:** [`note-local/plan/evaluation-plan/evaluation-strategy-and-plan.md`](../../../note-local/plan/evaluation-plan/evaluation-strategy-and-plan.md)  
**Vai trò trong luồng phối hợp nhóm:** **Giai đoạn 1 (Tiền đề dữ liệu)** — Hoàng chuẩn bị bộ 5 tài liệu mẫu sát thực tế ngân hàng, chạy qua pipeline `sync_dms` / `ingest_document` để vừa đo đạc kết quả thực nghiệm Tầng 1 (**Bảng số liệu 1**), vừa bàn giao Workspace đã `READY` (cùng tài liệu Kho tri thức đã `INDEXED`) cho Ngân thực hiện Giai đoạn 2.

---

## 1. Mục tiêu & Phạm vi Thực nghiệm của Hoàng (Scope & Deliverables)

1. **Chuẩn bị Bộ Dữ liệu Mẫu Chuẩn (`Golden Document Set` — 5 tệp đại diện):**
   - Khởi tạo/chọn 1 Hồ sơ cấp tín dụng mẫu (ví dụ: **Công ty Cổ phần Thép Hoà Bình** — `tax_code: 0101234567`, `cif_code: CIF000001`) trên Admin Portal (`/applications`) và tải văn bản quy định lên Kho tri thức (`/knowledge`).
   - Đảm bảo 5 tệp bao phủ đầy đủ các thách thức xử lý văn bản trong nghiệp vụ thẩm định tín dụng tại Việt Nam.
2. **Thực thi Pipeline Ingestion & Thu thập Log Có sẵn (Không cần viết thêm tool):**
   - Kích hoạt ARQ Worker xử lý 5 tệp qua `ocr.py` $\rightarrow$ `layout.py` $\rightarrow$ `table_parser.py` $\rightarrow$ `chunker.py` $\rightarrow$ `embedder.py` cho đến khi toàn bộ tài liệu đạt trạng thái `INDEXED` và Workspace chuyển sang `READY`.
   - Khai thác trực tiếp các nguồn dữ liệu đã lưu sẵn:
     - File `ocr/{content_id}.json` và `ocr/{content_id}.txt` trên **MinIO** (`credit-documents`).
     - Trường `raw_doc["stats"]` (`blocks`, `tables`, `ocr_pages`, `chars`) trong JSON kết quả.
     - Log worker `ingest_done` (`elapsed_ms`, `engine`, `pages`, `chunks`).
3. **Hoàn thành Bảng Số liệu 1 & Phối hợp Bảng Số liệu 4 cho Báo cáo Đồ án:**
   - Đo đạc và điền đầy đủ 5 chỉ số định lượng (`OCR-01` đến `OCR-05`) vào **Bảng 1** của Chương Thực nghiệm.
   - Phối hợp với Ngân ở bước cuối để phân tích nguyên nhân lỗi thuộc Tầng 1 (nếu có) trong **Bảng 4 (Error Breakdown)**.

---

## 2. Đặc tả Bộ 5 Tài liệu Mẫu Thực nghiệm (`Golden Document Set`)

Hoàng chuẩn bị và đưa vào hệ thống 5 tệp tài liệu với đặc trưng kỹ thuật rõ ràng để kiểm chứng từng nhánh thuật toán trong `backend/app/infrastructure/document_processing/`:

| Mã tệp | Loại tài liệu & Định dạng | Phân hệ nạp | Đặc trưng kỹ thuật cần có trong tệp | Nhánh thuật toán được kiểm chứng |
| :---: | :--- | :--- | :--- | :--- |
| **Tệp 1** | **Báo cáo tài chính / Bảng cân đối kế toán (PDF gốc — Digital Text Layer)** | Hồ sơ vay (`SourceDocument` qua `sync_dms`) | Có sẵn lớp văn bản điện tử (`text_layer`); chứa các bảng số liệu tài chính nhiều dòng, nhiều cột, có đường kẻ bảng. | `PdfEngine` (`extraction = "text_layer"`), `extract_pdf_tables` (`page.find_tables()`), lọc cột rỗng ảo và xuất Markdown Table. |
| **Tệp 2** | **Hồ sơ / Hợp đồng tín dụng lai (PDF lai — Hybrid Text + Scan)** | Hồ sơ vay (`SourceDocument` qua `sync_dms`) | Trong cùng 1 file PDF: một số trang là văn bản điện tử (`>= 20` ký tự thực), một số trang là ảnh chụp/scan phụ lục đính kèm. | Cơ chế tự động phân luồng từng trang trong `PdfEngine`: trang có chữ dùng `PyMuPDF`, trang thiếu chữ tự động render `200 DPI` chuyển sang `PaddleOcrModel (PP-OCRv5)`. |
| **Tệp 3** | **Văn bản pháp lý doanh nghiệp có Con dấu đỏ & Chữ ký số CA (PDF Scan / Ký số)** | Hồ sơ vay (`SourceDocument` qua `sync_dms`) | Trang văn bản có đóng dấu tròn đỏ đè lên chữ và có khung chữ ký điện tử (`Digitally signed by`, `Ký bởi:`, `Chữ ký số`, `OID.0.9.2342`...) kèm khung tên đơn vị. | Bộ lọc nhiễu tiếng Việt: `_is_ca_signature_text`, `_is_companion_seal_box`, `_is_narrow_seal_block`, `_clean_ocr_text` (lọc rác CJK và kích hoạt OCR khi trang scan chỉ có text layer của chữ ký số). |
| **Tệp 4** | **Ảnh chụp chứng từ / Phụ lục bảng biểu (`PNG` hoặc `JPEG`)** | Hồ sơ vay (`SourceDocument` qua `sync_dms`) | Tệp ảnh chụp Giấy đăng ký kinh doanh hoặc phụ lục bảng kê tài sản/doanh thu (không có khung kẻ vector của PDF). | `ImageEngine` (`PP-OCRv5`), quy đổi tọa độ pixel sang Point & `bbox_norm [0..1]` (`layout.py`), và heuristic dựng bảng từ dòng OCR `detect_tables_from_lines` (`_column_bands`). |
| **Tệp 5** | **Văn bản Quy định / Chính sách Cấp tín dụng nội bộ (PDF nhiều trang)** | Kho tri thức (`/knowledge` — `KnowledgeDocument` v1/v2) | Văn bản nhiều trang chia theo cấu trúc `Chương`, `Mục`, `Điều`, `Khoản`, có thiết lập ngày hiệu lực (`effective_date`, `expiry_date`). | Gom đoạn theo regex pháp lý tiếng Việt `group_lines_into_paragraphs` (`layout.py`) và quản lý phiên bản hiệu lực trên `/knowledge`. |

---

## 3. Quy trình Đo đạc Từng bước & Công thức Tính 5 Chỉ số (`OCR-01` $\rightarrow$ `OCR-05`)

Sau khi 5 tệp đã chạy qua Worker và đạt trạng thái `INDEXED`, Hoàng tải 5 file `ocr/{content_id}.json` từ MinIO cùng log terminal của ARQ Worker để thực hiện chấm điểm theo bảng quy chuẩn dưới đây:

### 3.1. Chi tiết Phương pháp Đo cho Từng Tiêu chí

1. **`OCR-01` — Độ chính xác phân luồng Hybrid (`Text Layer` vs. `OCR`):**
   - **Nguồn lấy số liệu:** Mở `ocr/{content_id}.json`, duyệt mảng `pages[]` và xem trường `pages[i].extraction` (`"text_layer"` hoặc `"ocr"`).
   - **Cách chấm:** Đối chiếu với thực tế từng trang của 5 tệp tài liệu (đặc biệt là Tệp 2 - PDF lai và Tệp 3 - PDF scan có chữ ký số). Trang có lớp chữ điện tử thật phải nhận `"text_layer"`; trang ảnh scan (hoặc trang scan chỉ dính khung text chữ ký số CA) phải tự động chuyển sang `"ocr"`.
   - **Công thức:** $\text{Accuracy}_{\text{routing}} = \frac{\text{Số trang chọn đúng chế độ trích xuất}}{\text{Tổng số trang của 5 tệp}} \times 100\%$ *(Kỳ vọng: **$100\%$**)*.

2. **`OCR-02` — Hiệu quả lọc nhiễu Chữ ký số CA & Con dấu đỏ:**
   - **Nguồn lấy số liệu:** File `ocr/{content_id}.txt` và mảng `blocks[]` trong `ocr/{content_id}.json` của các trang có chữ ký số / con dấu (Tệp 2, Tệp 3, Tệp 4).
   - **Cách chấm:** Đếm tổng số vùng chữ ký số CA + khung tên đơn vị đi kèm + con dấu đỏ xuất hiện trên file gốc, kiểm tra xem bao nhiêu vùng đã bị bộ lọc (`_is_ca_signature_text`, `_is_companion_seal_box`, `_clean_ocr_text`) loại bỏ sạch mà không làm mất chữ nội dung chính và không để lọt ký tự rác CJK (chữ Hán/Nhật) vào văn bản.
   - **Công thức:** $\text{Noise Filtering Rate} = \frac{\text{Số vùng chữ ký CA / con dấu được lọc sạch không sinh rác CJK}}{\text{Tổng số vùng chữ ký CA / con dấu thực tế}} \times 100\%$ *(Kỳ vọng: **$\ge 90\%$**)*.

3. **`OCR-03` — Độ chính xác nhận diện Bảng biểu (`Table Detection Rate`):**
   - **Nguồn lấy số liệu:** Trường `stats.tables` và các phần tử trong `blocks[]` có `block_type == "table"` trong `ocr/{content_id}.json`.
   - **Cách chấm:** Đếm tổng số bảng thực tế có trong 5 tệp tài liệu gốc, tách riêng thống kê cho 2 nguồn:
     - Nguồn PDF có lớp chữ (`extract_pdf_tables` trên Tệp 1, Tệp 2, Tệp 5).
     - Nguồn trang Scan / Ảnh chụp (`detect_tables_from_lines` trên Tệp 2, Tệp 3, Tệp 4).
   - **Công thức:** $\text{Table Detection Rate} = \frac{\text{Số bảng được nhận diện thành block\_type = "table"}}{\text{Tổng số bảng thực tế trong tài liệu gốc}} \times 100\%$ *(Kỳ vọng: **$\ge 85\%$**)*.

4. **`OCR-04` — Độ chuẩn xác cấu trúc Bảng Markdown & Số liệu (`Grid & Value Accuracy`):**
   - **Nguồn lấy số liệu:** Nội dung chuỗi Markdown của các khối `block_type == "table"` và thông tin `table.n_rows`, `table.n_cols`, `table.cells` trong `ocr/{content_id}.json`.
   - **Cách chấm:** Chọn ngẫu nhiên **15 dòng chỉ tiêu tài chính / nghiệp vụ quan trọng** từ các bảng đã trích xuất (ví dụ: *Doanh thu thuần, Lợi nhuận sau thuế, Tổng tài sản, Nợ ngắn hạn, Vốn góp thực tế...*). Kiểm tra từng dòng xem có giữ đúng gióng cột (không bị lệch cột sang năm trước/năm sau) và đúng hoàn toàn giá trị con số so với file gốc hay không.
   - **Công thức:** $\text{Grid \& Value Accuracy} = \frac{\text{Số dòng chỉ tiêu giữ đúng cột và đúng chính xác số liệu}}{\text{Tổng số dòng chỉ tiêu lấy mẫu (15 dòng)}} \times 100\%$ *(Kỳ vọng: **$\ge 90\%$**)*.

5. **`OCR-05` — Thời gian xử lý trung bình (`Ingestion Latency`):**
   - **Nguồn lấy số liệu:** Log sự kiện `ingest_done` của ARQ Worker (`elapsed_ms`, `pages`, `engine`).
   - **Cách chấm:** Ghi nhận tổng thời gian xử lý (`elapsed_ms`) và số trang của từng tệp, từ đó tính tốc độ trung bình (`ms/trang`) khi chạy `pymupdf` thuần (Tệp 1) so với khi kích hoạt `pymupdf+paddleocr` / `paddleocr` (Tệp 2, 3, 4).

---

## 4. Mẫu Bảng Thu thập Kết quả của Hoàng (Đưa trực tiếp vào Báo cáo Đồ án)

Hoàng điền số liệu thực tế sau khi chạy 5 tệp vào 2 bảng dưới đây:

### Bảng 1A — Thống kê Chi tiết theo Từng Tệp Tài liệu Mẫu

| Mã tệp | Tên tài liệu thực tế | `content_id` | Tổng số trang | Số trang `text_layer` | Số trang `ocr` | Số bảng thực tế | Số bảng nhận diện (`stats.tables`) | Engine ghi nhận | Thời gian `elapsed_ms` | Trung bình (`ms/trang`) |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: |
| **Tệp 1** | BCTC PDF gốc (Digital) | `...` | ... | ... | ... | ... | ... | `pymupdf` | ... | ... |
| **Tệp 2** | Hồ sơ PDF lai (Text + Scan) | `...` | ... | ... | ... | ... | ... | `pymupdf+paddleocr` | ... | ... |
| **Tệp 3** | Văn bản Scan có Dấu & CA | `...` | ... | ... | ... | ... | ... | `pymupdf+paddleocr` | ... | ... |
| **Tệp 4** | Ảnh chụp chứng từ (`PNG/JPG`) | `...` | ... | 0 | ... | ... | ... | `paddleocr` | ... | ... |
| **Tệp 5** | Quy định tín dụng (`/knowledge`) | `...` | ... | ... | ... | ... | ... | `pymupdf` | ... | ... |

### Bảng 1B — Tổng hợp Kết quả Thực nghiệm Tầng 1 (Bảng Số liệu Vàng số 1 trong Báo cáo)

| Mã tiêu chí | Tên chỉ số đánh giá | Kết quả đo đạc (Số lượng / Mẫu) | Tỷ lệ đạt (`%`) / Giá trị | Mục tiêu kỳ vọng | Đánh giá |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **OCR-01** | **Độ chính xác phân luồng Hybrid (`Text Layer` vs. `OCR`)** | `... / ...` trang | `... %` | $100\%$ | Đạt / Chưa đạt |
| **OCR-02** | **Hiệu quả lọc nhiễu Chữ ký số CA & Con dấu đỏ** | `... / ...` vùng nhiễu | `... %` | $\ge 90\%$ | Đạt / Chưa đạt |
| **OCR-03** | **Độ chính xác nhận diện Bảng biểu (`Table Detection Rate`)** | `... / ...` bảng | `... %` | $\ge 85\%$ | Đạt / Chưa đạt |
| **OCR-04** | **Độ chuẩn xác cấu trúc Bảng Markdown & Số liệu (`Grid & Value`)** | `... / 15` dòng chỉ tiêu | `... %` | $\ge 90\%$ | Đạt / Chưa đạt |
| **OCR-05** | **Thời gian xử lý trung bình (`Ingestion Latency`)** | • `pymupdf`: `... ms/trang`<br>• `paddleocr`: `... ms/trang` | `... ms/trang` | Có số liệu thực nghiệm | Hoàn tất |

---

## 5. Checklist Bàn giao Giai đoạn 1 từ Hoàng sang Ngân (Handoff Checklist)

Trước khi nhắn Ngân bắt đầu chạy bộ 30 câu hỏi thực nghiệm (Giai đoạn 2), Hoàng kiểm tra và bàn giao các thông tin sau:
- [ ] **ID Workspace đã `READY`:** Cung cấp `workspace_id`, `application_id`, tên doanh nghiệp, `tax_code`, `cif_code` đã được phân công chuyên viên thẩm định.
- [ ] **Danh sách `content_id` của 5 tệp tài liệu:** Cung cấp danh sách `content_id` (đã đạt trạng thái `INDEXED`) của 4 tệp hồ sơ vay và 1 tệp quy định tín dụng trên `/knowledge`.
- [ ] **Đáp án gốc của 5 tệp tài liệu (`Ground Truth Numbers`):** Ghi chú nhanh các con số chuẩn trong 5 file PDF/ảnh gốc (ví dụ: Doanh thu thuần, LNST, Vốn góp thực tế, Nợ vay ngân hàng trên BCTC, các ngưỡng tỷ lệ trong văn bản Quy định tín dụng) để Ngân dùng làm đáp án chuẩn đối chiếu cột `Answer Correctness` và `Citation Groundedness`.
