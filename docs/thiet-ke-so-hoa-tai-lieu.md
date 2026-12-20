## 3.4. Thiết kế quy trình số hóa tài liệu

Số hóa tài liệu là năng lực nền của hệ thống. Quy trình gồm bốn bước nối tiếp là OCR, chia đoạn, sinh vector và đánh chỉ mục. Quy trình chạy độc lập và bất đồng bộ **trước** khi agent được gọi. Nhờ vậy agent chỉ tìm kiếm trên dữ liệu đã chuẩn hóa, không phải đọc tệp gốc. Quy trình dùng chung cho hai nguồn: hồ sơ doanh nghiệp của từng workspace và văn bản quy định trong kho tri thức. Cả hai cùng trỏ tới bảng `document_contents` và đi qua một dịch vụ duy nhất là `IngestionService`.

Thiết kế xoay quanh một ràng buộc của bài toán thẩm định tín dụng. **Mọi con số agent nêu ra phải truy được về đúng trang và đúng vị trí trên tài liệu gốc.** Vì vậy pipeline không chỉ trích xuất văn bản. Ở mọi bước, nó giữ lại dấu vết gồm số trang, tọa độ khối, phiên bản xử lý và độ tin cậy.

### 3.4.1. Tổng quan quy trình

```mermaid
flowchart TB
    UP[Tải lên hoặc đồng bộ từ DMS] --> SAVE[Lưu tệp gốc lên MinIO<br/>tính SHA-256 chống trùng]
    SAVE --> Q[Commit rồi đưa vào hàng đợi ARQ<br/>job_id = ingest:content_id]
    Q --> W[Worker nhận việc<br/>version = processing_version + 1]

    subgraph OCR[Bước 1 - OCR và chuẩn hóa]
      direction TB
      FMT{Định dạng}
      FMT -->|PDF| PG[Xét từng trang]
      FMT -->|Ảnh| FORCE[OCR mọi trang]
      FMT -->|Word, text| TXT[Đọc trực tiếp]
      PG --> TL[Đọc text layer + bảng]
      TL --> ENOUGH{Từ 50 ký tự trở lên?}
      ENOUGH -->|Có| KEEP[Giữ text layer]
      ENOUGH -->|Không, trang scan| RUN[Dựng ảnh 200 DPI<br/>lọc dấu đỏ, tự xoay<br/>RapidOCR dò + VietOCR đọc]
      FORCE --> RUN
      RUN --> CMP[Chọn nguồn nhiều chữ hơn<br/>tính độ tin cậy, gắn Cần kiểm tra]
    end
    W --> FMT
    KEEP --> RAW
    CMP --> RAW
    TXT --> RAW
    RAW[Ghi JSON từng trang rồi mới ghi manifest<br/>cùng bản text thuần<br/>status = TEXT_EXTRACTED]

    RAW --> CH[Bước 2 - Chia đoạn<br/>gom khối cùng trang, bảng tách riêng]
    CH --> EM[Bước 3 - Sinh vector BGE-M3 1024 chiều<br/>theo lô 32 đoạn]
    EM --> IDX[Bước 4 - Một giao dịch:<br/>đánh dấu đoạn cũ superseded_at<br/>chèn đoạn mới vào pgvector HNSW]
    IDX --> DONE[status = INDEXED<br/>cập nhật tiến độ workspace]
    DONE --> READY{Còn tài liệu đang xử lý?}
    READY -->|Không, có ít nhất 1 INDEXED| WS[Workspace READY<br/>sinh trang thẩm định]
    READY -->|Còn| WAIT[Báo tiến độ qua SSE]
```

*Hình 3.x. Biểu đồ hoạt động của quy trình số hóa tài liệu.*

Vòng đời của một tài liệu được mô tả bằng bốn trạng thái. Trạng thái nằm ở cột `document_contents.status`, và trạng thái cuối quyết định agent có tìm thấy tài liệu hay không.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Tải lên và đưa vào hàng đợi
    PENDING --> TEXT_EXTRACTED: OCR xong, đã ghi JSON từng trang
    TEXT_EXTRACTED --> INDEXED: Đã sinh vector và đánh chỉ mục
    PENDING --> FAILED: Tệp hỏng, định dạng không hỗ trợ,<br/>hết 3 lần thử, hoặc bị dọn khi kẹt
    TEXT_EXTRACTED --> FAILED: Lỗi sinh vector sau 3 lần thử
    FAILED --> PENDING: Người dùng bấm Thử lại
    INDEXED --> TEXT_EXTRACTED: Xử lý lại, tạo phiên bản mới
    INDEXED --> [*]
```

*Hình 3.y. Trạng thái của tài liệu (Document).*

Các quyết định thiết kế chính của khung điều phối:

| Vấn đề | Giải pháp | Lý do |
| :--- | :--- | :--- |
| Không để API chờ OCR | Người gọi chỉ lưu tệp, **commit** rồi mới đưa việc vào hàng đợi. Worker làm phần còn lại | Nếu enqueue trước khi commit, worker có thể đọc thấy bản ghi chưa tồn tại |
| Chống xử lý trùng | `job_id` cố định theo `ingest:<content_id>`. Tài liệu đã `INDEXED` thì bỏ qua, trừ khi có cờ `force` | Cùng một tài liệu bị yêu cầu hai lần không làm hai lần việc |
| Lỗi tạm và lỗi vĩnh viễn | Lỗi tạm (OCR engine bận, API embedding lỗi) thử lại tối đa 3 lần, giãn cách 30 rồi 60 giây. Lỗi vĩnh viễn (tệp hỏng, sai định dạng) đánh dấu `FAILED` ngay | Không phí thời gian thử lại việc chắc chắn thất bại |
| Worker chết giữa chừng | Mỗi trang xử lý xong ghi một nhịp tim lên Redis (`page:3/12`). Tác vụ nền quét các tài liệu kẹt ở `PENDING` / `TEXT_EXTRACTED` quá 6 phút mà không có nhịp tim thì chuyển `FAILED` kèm thông báo "nhấn Thử lại" | Người dùng không phải nhìn một tài liệu quay mãi |
| Hủy tác vụ | Cờ hủy được kiểm tra **giữa các trang** | Dừng được tác vụ đang chạy mà không giết tiến trình giữa chừng |
| Lỗi từng phần (partial failure) | Workspace chuyển `READY` khi không còn tài liệu đang xử lý và có ít nhất một tài liệu `INDEXED`, kèm cờ `has_failures`. Chỉ khi hỏng toàn bộ mới báo thất bại | Một tệp scan hỏng không chặn cả hồ sơ vay |

### 3.4.2. Thiết kế OCR

OCR là bước quyết định chất lượng của mọi bước sau. Hồ sơ vay của doanh nghiệp Việt Nam có đặc thù mà OCR thông thường xử lý kém: tiếng Việt có dấu, con dấu đỏ đóng đè lên chữ, chữ ký số của đơn vị chứng thực, trang scan bị xoay ngang, và bảng báo cáo tài chính không có đường kẻ. Thiết kế OCR giải quyết lần lượt từng vấn đề này.

**a. Tự nhận biết trang có lớp chữ hay trang scan.** Hệ thống quyết định theo **từng trang**, không theo cả tệp. Mỗi trang PDF được đọc text layer trước. Trang có ít hơn 50 ký tự mới bị coi là trang scan và chuyển sang OCR. Nhờ vậy PDF lai (vài trang xuất từ phần mềm, vài trang scan chữ ký, phụ lục) vẫn được xử lý đúng. Trang có text layer không phải chạy OCR nên vừa nhanh vừa chính xác tuyệt đối. Nếu cả hai nguồn cùng có kết quả, hệ thống giữ nguồn nhiều chữ hơn. Thêm một giới hạn 300 trang OCR mỗi tài liệu để chặn tài liệu quá lớn chiếm worker.

**b. Hai mô hình ghép lại: RapidOCR dò, VietOCR đọc.** RapidOCR (ONNX) chỉ làm bước dò vùng chữ vì nhanh hơn khoảng 3 đến 4 lần trên CPU. VietOCR đảm nhiệm bước nhận dạng vì hỗ trợ đầy đủ 52 ký tự có dấu tiếng Việt. Mô hình nạp lười một lần mỗi tiến trình, có khóa luồng. Giao diện `OcrModel` cho phép thay mô hình khác mà không sửa pipeline.

**c. Lọc con dấu đỏ trước khi đọc.** Con dấu đỏ đóng đè lên tên người ký và chức danh là nguyên nhân phổ biến gây đọc sai. Hệ thống tạo mặt nạ trong không gian màu HSV cho các pixel đỏ, giữ lại những pixel có kênh đỏ vượt trội so với xanh lục và xanh lam, **loại khỏi mặt nạ các pixel tối** rồi xóa phần còn lại thành màu trắng. Bước loại pixel tối là điểm quan trọng: chữ đen hoặc xám nằm bên dưới con dấu được giữ nguyên, nên chữ ký và nội dung bị dấu đè vẫn đọc được.

**d. Loại bỏ nhiễu có chủ đích.** Ba loại nhiễu bị loại ngay từ đầu để chúng không lọt vào chỉ mục:
- Ký tự CJK và ký hiệu hình học mà OCR đọc nhầm từ họa tiết con dấu.
- Khung chữ ký số (nhận ra bằng mẫu "Digitally signed", "Ký bởi", `MST:`...) và khung tên công ty nhỏ nằm cạnh khung đó.
- Khung con dấu hẹp nhiều dòng ngắn. Nếu trang chỉ còn các khung như vậy thì coi là chưa có chữ thật và chuyển sang OCR.

**e. Tự xoay trang.** Khi đa số khung chữ dò được nằm dọc, hệ thống thử xoay 90° và 270° trên tối đa 8 dòng mẫu dài nhất, đọc thử cả hai chiều, rồi chọn chiều có điểm cao hơn (xác suất nhận dạng nhân với số ký tự chữ và số). Cách này tránh được lỗi lật ngược 180° mà việc đoán một chiều dễ gây ra. Sau khi OCR, tọa độ được **ánh xạ ngược về trang gốc**, nên khung tô sáng trên trình xem vẫn nằm đúng chỗ dù ảnh đã bị xoay lúc xử lý.

**f. Giữ bảng và tọa độ từng khối.** Bảng là nơi chứa số liệu quan trọng nhất của hồ sơ tín dụng, nên được xử lý như một thực thể riêng:
- Với PDF có text layer, bảng được dò bằng bộ dò của PyMuPDF. Hệ thống bỏ các cột rỗng do nét kẻ dày bị tách thành cột ảo, và đưa bảng vào đúng vị trí trong luồng đọc theo tọa độ dọc.
- Với trang scan, không có đường kẻ để dựa vào, hệ thống dựng lưới từ vị trí các dòng chữ. Dòng được gom thành hàng theo trục y, cột được xác định bằng cách hợp các khoảng ngang chồng lấn. Một vùng chỉ được nhận là bảng khi có ít nhất 3 hàng liên tiếp và đa số hàng thật sự trải trên nhiều cột, nhờ đó đoạn văn hai mảnh không bị nhận nhầm. Hệ thống cho phép xen vài dòng một ô (chữ xuống dòng trong ô, hoặc đề mục nhóm trong báo cáo tài chính) để không làm đứt bảng.
- Bảng được lưu ở hai dạng: Markdown để chia đoạn và embedding, và ô có tọa độ (hàng, cột, gộp ô) để hiển thị.

Mọi khối đều lưu tọa độ ở hai dạng: tuyệt đối theo point của trang gốc và chuẩn hóa về khoảng 0 đến 1. Dạng thứ hai giúp giao diện tô sáng đúng chỗ ở mọi mức thu phóng.

**g. Gắn nhãn "Cần kiểm tra" theo độ tin cậy.** Mỗi trang OCR có điểm tin cậy là trung bình của điểm từng khối, **trọng số theo số ký tự**, để một dòng tiêu đề ngắn không lấn át cả trang. Trang được gắn "Cần kiểm tra" kèm lý do cụ thể khi thỏa một trong các điều kiện:

| Mã lý do | Điều kiện |
| :--- | :--- |
| `LOW_CONFIDENCE` | Điểm tin cậy trang dưới 0,80 |
| `MANY_DROPPED_LINES` | Hơn 10% số dòng bị loại vì điểm dưới 0,50 |
| `PAGE_SKIPPED` | Không đọc được gì từ trang |
| `OCR_WARNING` | Có cảnh báo trong quá trình xử lý (vượt giới hạn trang, lỗi riêng trang) |

Dòng có điểm dưới 0,50 bị loại hẳn thay vì giữ lại với điểm thấp, vì một con số đọc sai còn nguy hiểm hơn một chỗ trống. Danh sách trang cần kiểm tra và điểm tổng của tài liệu được tóm tắt vào cột `ocr_summary`, nên màn hình danh sách tài liệu hiển thị được ngay mà không phải mở từng tệp OCR.

**h. Lỗi một trang không làm hỏng cả tài liệu.** Lỗi ở một trang được ghi vào cảnh báo của trang đó, các trang còn lại vẫn xử lý bình thường. Chỉ khi toàn bộ tài liệu không có chữ nào mới báo lỗi. Riêng lỗi hạ tầng (OCR engine không khởi tạo được) mới được ném lên để worker thử lại.

**Chuẩn hóa đầu ra.** Kết quả OCR được viết thành JSON có phiên bản schema (`RAW_SCHEMA_VERSION`), gồm engine, hệ tọa độ, thống kê và danh sách trang. Mỗi khối có mã `p{trang}-b{thứ tự}`, loại (`text` hoặc `table`), nguồn (`text_layer` hoặc `ocr`), điểm tin cậy và hai dạng tọa độ. Định dạng này tách OCR khỏi các bước sau: đổi mô hình OCR không ảnh hưởng chia đoạn hay giao diện trích dẫn.

### 3.4.3. Chia đoạn

Đoạn (chunk) là đơn vị mà agent tìm thấy và trích dẫn. Chất lượng chia đoạn quyết định agent có lấy được đúng số liệu hay không. Thiết kế dựa trên bốn nguyên tắc:

1. **Đoạn không bao giờ vắt qua trang.** Các khối liên tiếp được gom lại tới tối đa 1.200 ký tự, nhưng gặp trang mới là ngắt đoạn. Nhờ vậy mỗi đoạn có đúng một số trang, và trích dẫn mở được đúng trang đó.
2. **Bảng luôn là đoạn riêng.** Gặp bảng thì đoạn văn đang gom được ngắt ra, bảng thành đoạn của mình. Số liệu của bảng không bị trộn với văn bản xung quanh, và agent không nhầm một con số trong chú thích với một ô của bảng.
3. **Bảng dài cắt theo hàng và lặp lại dòng tiêu đề.** Bảng vượt 1.200 ký tự được cắt theo **hàng**, không cắt giữa dòng. Mỗi đoạn con đều mang lại hàng tiêu đề cột. Nhờ đó khi truy hồi chỉ được đoạn thứ ba của bảng cân đối kế toán, agent vẫn biết cột nào là năm nào, thay vì nhìn một dãy số không nhãn.
4. **Khối văn bản dài cắt chồng lấn 150 ký tự, căn theo ranh giới từ.** Điểm cắt lùi về khoảng trắng gần nhất để không làm đứt từ tiếng Việt. Phần chồng lấn cũng căn vào đầu từ kế tiếp. Văn bản không có khoảng trắng (chuỗi số dài) mới cắt trượt cố định.

Mỗi đoạn mang theo `page_number`, `paragraph_index` (khối đầu tiên của đoạn) và danh sách `bounding_boxes` của tất cả khối đã gom. Đoạn bảng có thêm nhãn `type: table` trong tọa độ.

### 3.4.4. Sinh vector và đánh chỉ mục

Các đoạn được gửi tới model embedding BGE-M3 qua giao diện tương thích OpenAI, theo lô 32 đoạn, ra vector 1.024 chiều. Bộ sinh vector kiểm tra kích thước trả về: ít chiều hơn cấu hình thì báo lỗi ngay thay vì ghi dữ liệu sai vào chỉ mục. Nhiều chiều hơn thì cắt bớt và chuẩn hóa lại độ dài vector. Mỗi đoạn ghi kèm tên model và số chiều đã dùng, nên khi đổi model sau này vẫn biết đoạn nào cần sinh lại.

Đoạn được lưu vào bảng `document_chunks` (PostgreSQL với pgvector) cùng số trang, thứ tự khối, tọa độ và phiên bản xử lý. Chỉ mục vector là HNSW theo khoảng cách cosine, ngoài ra có chỉ mục riêng chỉ phủ các đoạn đang hiện hành. Đây là điều kiện để mỗi đoạn tìm thấy trong bước truy xuất lai (mục 3.3) mở ngược được về đúng khung trên đúng trang: `chunk_id` cho biết trang, tọa độ cho biết vị trí cần tô sáng.

Ngoài chỉ mục vector, kết quả OCR còn được lưu ở MinIO thành JSON theo từng trang, để trình xem tài liệu đọc được từng trang với khối, bảng và tọa độ mà không phải tải cả tài liệu.

### 3.4.5. Phiên bản hóa

Mỗi lần xử lý tài liệu tạo một **phiên bản** mới (`processing_version` tăng thêm 1). Lý do cần phiên bản hóa: người dùng có thể xử lý lại tài liệu (đổi model OCR, sửa lỗi trang, cập nhật cách chia đoạn), trong khi các câu trả lời cũ của agent đang trích dẫn các đoạn của lần xử lý trước.

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as MinIO
    participant D as document_chunks
    participant C as Citation cũ
    W->>S: Ghi pages/1..N.json của v2
    W->>S: Ghi manifest.json của v2 (dấu hiệu đã đủ trang)
    W->>D: Một giao dịch: đoạn v1 gán superseded_at
    W->>D: Cùng giao dịch: chèn đoạn v2
    Note over D: Tìm kiếm chỉ thấy đoạn superseded_at IS NULL
    C->>D: Mở trích dẫn trỏ tới đoạn v1
    D-->>C: Vẫn còn nguyên, kèm tọa độ
    C->>S: Đọc ocr/id/v1/pages/N.json
    S-->>C: JSON v1 vẫn khớp
```

Cơ chế gồm bốn điểm:

- **Đoạn cũ chỉ bị đánh dấu thay thế, không bị xóa.** Cột `superseded_at` được gán thời điểm xử lý lại. Mọi truy vấn tìm kiếm và hiển thị lọc theo điều kiện `superseded_at IS NULL`, nên agent chỉ thấy bộ đoạn mới nhất. Bản ghi `Citation` cũ vẫn trỏ được tới đoạn đã bị thay thế để mở lại đúng chỗ đã trích.
- **Thay đoạn trong một giao dịch.** Việc đánh dấu bộ cũ và chèn bộ mới nằm chung một giao dịch cơ sở dữ liệu. Không có thời điểm nào tài liệu không có đoạn nào, hoặc có hai bộ đoạn cùng hiện hành.
- **Dữ liệu OCR cũng được phiên bản hóa.** Mỗi lần xử lý ghi vào thư mục riêng `ocr/<id>/v<n>/`, không ghi đè. Nếu ghi đè, tọa độ và nội dung trang trong JSON sẽ lệch khỏi các đoạn cũ mà trích dẫn đang trỏ tới.
- **Manifest ghi sau cùng làm dấu hoàn tất.** Các trang được ghi trước, tệp `manifest.json` ghi sau. Có manifest nghĩa là đã đủ trang, nên một lần ghi dở khi worker chết không bị đọc nhầm là bản hoàn chỉnh. Trình đọc vẫn đọc được các định dạng lưu trữ cũ (một tệp mỗi lần chạy, và tệp trước khi có phiên bản) nên dữ liệu đã nạp trước đây không phải chuyển đổi.

### 3.4.6. Các điểm đáng chú ý của thiết kế

| Điểm thiết kế | Giá trị mang lại |
| :--- | :--- |
| Quyết định OCR theo từng trang, ưu tiên text layer | Xử lý được PDF lai, nhanh và chính xác ở các trang có chữ sẵn |
| Lọc con dấu đỏ giữ nguyên chữ tối bên dưới | Đọc được tên người ký và chức danh bị dấu đè |
| Loại khung chữ ký số và con dấu khỏi nội dung | Chỉ mục không bị nhiễm chuỗi chứng thư, tên đơn vị lặp lại |
| Tự xoay trang bằng đọc thử hai chiều, ánh xạ tọa độ ngược | Trang scan xoay ngang vẫn đọc đúng và tô sáng đúng vị trí |
| Dựng bảng từ vị trí chữ cho trang scan | Có bảng số liệu cả khi không có đường kẻ |
| Điểm tin cậy theo trọng số ký tự, loại dòng dưới 0,50, nhãn "Cần kiểm tra" kèm lý do | Con người biết chính xác trang nào cần soát, số sai không lặng lẽ lọt vào chỉ mục |
| Đoạn không vắt trang, bảng tách riêng, bảng dài cắt theo hàng và lặp tiêu đề | Trích dẫn đúng một trang, số liệu không bị trộn, mỗi đoạn bảng tự đọc hiểu được |
| Phiên bản hóa cả đoạn lẫn JSON OCR, manifest làm dấu hoàn tất | Xử lý lại an toàn, trích dẫn cũ luôn mở được |
| Giao diện thay thế được cho OCR (`OcrModel`) và embedding (`Embedder`) | Đổi mô hình không sửa code nghiệp vụ |
| Nhịp tim, thử lại phân loại lỗi, tác vụ dọn tài liệu kẹt, lỗi từng phần | Hệ thống tự phục hồi, một tệp hỏng không chặn cả hồ sơ |

**Giới hạn hiện tại.** Tệp Word (DOCX) được đọc trực tiếp, coi là một trang và không có tọa độ, nên trích dẫn từ Word chỉ chỉ tới trang 1 mà không tô sáng được vị trí. Định dạng DOC cũ cần LibreOffice để chuyển đổi. Bộ dựng bảng cho trang scan là heuristic, đáng tin với bảng báo cáo tài chính nhiều cột nhưng có thể bỏ sót bảng quá thưa.
