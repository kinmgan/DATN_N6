# Thuyết minh Trang Thẩm định (Appraisal): Luồng Nghiệp vụ, Ràng buộc & Luồng Code

> Tài liệu hệ thống hóa cơ chế hoạt động của phân hệ **Trang Thẩm định (`appraisal`)** — bao gồm mối quan hệ giữa **4 giai đoạn tiến trình** với **Template thẩm định**, các **ràng buộc nghiệp vụ**, và **luồng chạy thực tế trong code** (Frontend ↔ Backend ↔ Worker).

---

## 1. Giải đáp nhanh: 4 bước trên thanh tiến trình và Template thẩm định

4 bước hiển thị trên thanh tiến trình dọc bên trái (`StageRail`) **không phải là 4 trang tách rời ngoài template**, mà là **4 Giai đoạn (Stage 1 → 4)** được backend gom nhóm động từ chính các trang (`AppraisalPage`) trong Template thẩm định đang gắn với hồ sơ (không lưu thêm bảng mới trong CSDL).

Cụ thể, trong `backend/app/modules/appraisal/services/flow.py` (`STAGE_BY_PAGE_TITLE`), hệ thống ánh xạ theo **tên trang (`page.title`)** của template:

| Giai đoạn (StageRail) | Các trang trong Template thuộc giai đoạn này | Ghi chú vận hành |
|---|---|---|
| **1. Tiếp nhận hồ sơ** (`STAGE_INTAKE`) | `Kiểm tra tiếp nhận hồ sơ` | Bộ mẫu mặc định 7 trang khi seed trong `defaults.py` **chưa có** trang này. Khi Admin tạo thêm trang có đúng tiêu đề `"Kiểm tra tiếp nhận hồ sơ"` trong template đang kích hoạt, trang này tự rơi vào Bước 1 (ví dụ 4 section → `4/4 mục`). Nếu template không có trang này, Bước 1 có `0` mục và tự động tính là `PASS`. |
| **2. Sàng lọc sơ bộ** (`STAGE_SCREENING`) | `Pháp lý`, `Quan hệ tín dụng` | Khi bấm vào Bước 2, phía trên vùng tờ trình sẽ xuất hiện **2 tab** để chuyển qua lại giữa 2 trang này. |
| **3. Thẩm định chi tiết** (`STAGE_DETAIL`) | `Kinh doanh`, `Tài chính`, `Phương án vay`, `Tài sản bảo đảm` *(chỉ hiện khi hồ sơ có TSBĐ)* | Mọi trang mới do Admin tự tạo có tên không nằm trong bảng ánh xạ đều mặc định rơi vào giai đoạn này. |
| **4. Tổng hợp rủi ro** (`STAGE_SUMMARY`) | `Điều kiện và rủi ro` | Chỉ mở khóa sau khi cả 3 giai đoạn trước đều đạt (`PASS`). |

---

## 2. Kiến trúc dữ liệu nền tảng

Phân hệ Appraisal tách bạch thành **2 tầng bảng** (migration `0009_appraisal_tables.py`):

### 2.1. Tầng Template (Do Admin quản lý — sửa tại chỗ, xóa mềm khi đã được tham chiếu)
File: `backend/app/modules/appraisal/models/template.py`

```
AppraisalTemplate (tối đa 1 template is_active = true)
  └── AppraisalPage (title, position, show_condition: NULL | HAS_COLLATERAL)
        └── AppraisalSection (đơn vị sinh AI: 1 lần sinh = 1 section = tối đa 1 turn)
              └── AppraisalField (code, name, source_type, data_type, options, hint, source_key, formula_key)
```

* **3 kiểu bố cục (`AppraisalLayout`) của Section:**
  * `SINGLE`: bảng 1 cột giá trị (thông tin doanh nghiệp, nhu cầu vốn...).
  * `PERIOD`: bảng nhiều cột theo kỳ tài chính (`2024`, `2025-6T`, `2025-Q2`).
  * `LIST`: bảng danh sách nhiều dòng (dư nợ CIC, danh sách tài sản bảo đảm, rủi ro...).
* **4 loại nguồn dữ liệu (`AppraisalSourceType`) của Field:**
  * `SYSTEM`: code tự kéo từ **LOS / CIC / T24** theo danh mục `source_key` cố định (`catalog.py`).
  * `EXTRACT`: AI điều tra tài liệu hồ sơ (và kho tri thức `knowledge_base`) để trích xuất kèm trích dẫn (`evidence_id`).
  * `FORMULA`: code tự tính **lúc đọc** theo danh mục `formula_key` cố định (ROS, ROE, tỷ lệ vốn tự có, tỷ lệ bảo đảm...), không lưu vào DB.
  * `COMMENTARY`: đoạn nhận xét cuối cùng (`final_answer`) của AI cho mỗi section — hệ thống tự tạo đúng 1 field/section.

### 2.2. Tầng Bản ghi theo hồ sơ (Append-Only — Chỉ thêm dòng)
File: `backend/app/modules/appraisal/models/records.py`

> **Ràng buộc CSDL:** Trigger ở migration `0009` chặn hoàn toàn `UPDATE`, `DELETE`, `TRUNCATE` trên các bảng ghi nhận kết quả & nhật ký để đảm bảo tính minh bạch kiểm toán (auditability).

* `AppraisalWorkspaceTemplate`: chốt cố định hồ sơ dùng `template_id` nào (gắn một lần khi hồ sơ `READY`).
* `AppraisalGeneration`: ghi mỗi lần sinh một section. Không lưu cột `status` — trạng thái (`NOT_GENERATED`, `GENERATING`, `DONE`, `FAILED`) được suy ra lúc đọc từ `InteractionTurn` và `AppraisalBlockEvent`. Lưu kèm ảnh chụp `fields_used` và `source_fingerprint`.
* `AppraisalFieldValue`: lưu từng ô giá trị của lần sinh (`SYSTEM` và `EXTRACT`), gắn `evidence_id` và mảng cờ `flags` (`SOURCE_MISMATCH`, `CITATION_DROPPED`, `FORMAT_ERROR`).
* `AppraisalPageVersion`: lưu từng phiên bản tài liệu TipTap (`doc` JSON) của trang, kèm `base_version_no` để phục vụ gộp 3 chiều.
* `AppraisalBlockEvent`: nhật ký kiểm toán mọi hành động (`GENERATE`, `REGENERATE`, `GENERATION_FAILED`, `DISABLE`, `ENABLE`, `CREATE`, `EDIT`, `MOVE`, `HIDE`, `UNHIDE`, `REMOVE_FROM_PAGE`, `RESOLVE_CONFLICT`).

---

## 3. Luồng nghiệp vụ & Các ràng buộc (Business Rules)

### 3.1. Khởi tạo tự động khi hồ sơ sẵn sàng (`READY`)
File: `backend/app/modules/appraisal/services/page_bootstrap.py`
1. Sau khi hồ sơ hoàn tất đồng bộ tài liệu và chuyển trạng thái `CREATED → READY`, hệ thống gọi `enqueue_appraisal_on_ready(workspace_id)`.
2. Dùng PostgreSQL advisory lock (`appraisal:{workspace_id}`) để tránh 2 worker khởi tạo trùng.
3. Gắn template đang `is_active = true`, lọc trang theo `show_condition` (bỏ qua *Tài sản bảo đảm* nếu `has_collateral = false`), tạo `version_no = 1` cho từng trang (chỉ chứa các khối `appraisalSection` theo thứ tự template).
4. Chỉ đẩy vào hàng đợi các section `NOT_GENERATED` thuộc **giai đoạn đang mở** (ban đầu là Giai đoạn 1). Mỗi section được tách thành **1 job độc lập** để không vượt timeout và không chặn luồng nạp tài liệu.

### 3.2. Cơ chế Cổng khóa 4 giai đoạn (Screening Gate)
File: `backend/app/modules/appraisal/services/flow.py`

* **Nguyên tắc khóa nối tiếp:**
  * Giai đoạn 1 luôn mở (`locked = false`).
  * Giai đoạn $k$ ($k \ge 2$) chỉ mở khi giai đoạn $k-1$ đang mở **và** có kết luận `PASS`.
  * Khi một giai đoạn bị khóa:
    * Frontend không gọi API tải nội dung trang, hiển thị banner lý do khóa ở `StagePanel`.
    * Backend chặn mọi yêu cầu `POST /sections/{section_id}/generate` thuộc giai đoạn khóa bằng lỗi `409 Conflict`.
* **Quy tắc tính kết luận của từng giai đoạn (tính động lúc đọc):**
  1. Nếu còn bất kỳ section nào trong giai đoạn có trạng thái khác `DONE` (`NOT_GENERATED`, `GENERATING`, `FAILED`) → trạng thái giai đoạn là `PENDING` (chưa xử lý xong).
  2. Khi mọi section đã `DONE`, hệ thống tổng hợp các **ô kết luận (verdict fields)** còn hiệu lực:
     * **Ô `ket_luan_sang_loc`** (`EXTRACT`, kiểu `CHOICE`, có ở các mục như *Đăng ký doanh nghiệp*, *Ngành nghề và chính sách*):
       * `"Đạt"` → `PASS`
       * `"Cần bổ sung"` hoặc để trống / giá trị lạ → `NEEDS_SUPPLEMENT`
       * `"Không đạt"` → `FAIL`
     * **Ô `cic.risk_group`** (`SYSTEM`, ở mục *Tổng hợp CIC* — do code tự chấm):
       * Nhóm nợ `1` hoặc `2` → `PASS` *(nhóm 2 là rủi ro, vẫn cho đi tiếp để tổng hợp ở bước 4)*
       * Nhóm nợ `3`, `4`, `5` (nợ xấu) → `FAIL`
       * Không có dữ liệu CIC → `NEEDS_SUPPLEMENT`
  3. Lấy **mức nghiêm trọng cao nhất** trong tất cả các ô kết luận còn hiệu lực: `FAIL > NEEDS_SUPPLEMENT > PASS`.
  4. Giai đoạn không có ô kết luận nào (ví dụ Giai đoạn 3, 4) tự động `PASS` ngay khi tất cả section trong giai đoạn đều `DONE`.
* **Cách chuyên viên xử lý khi bị chặn (`NEEDS_SUPPLEMENT` / `FAIL`):**
  * **Cách 1:** Bổ sung tài liệu vào hồ sơ rồi bấm **Sinh lại** ở mục bị cảnh báo.
  * **Cách 2:** Nếu nhận định AI kết luận sai (hoặc có ngoại lệ nghiệp vụ), chuyên viên bấm **Vô hiệu hóa (Disable)** ô kết luận đó (bắt buộc chọn lý do `FeedbackReason` + nhập giải trình, ghi nhận vào `AppraisalBlockEvent`). Ô bị vô hiệu hóa sẽ bị loại khỏi phép tính verdict → giai đoạn chuyển sang `PASS` và mở khóa bước sau.

### 3.3. Ràng buộc biên tập tờ trình & Chống ghi đè (3-Way Merge)
Files: `backend/app/modules/appraisal/services/page_merge.py`, `frontend/user-app/src/components/appraisal/AppraisalEditor.tsx`

* **Phân quyền chỉnh sửa theo loại khối:**
  * Chuyên viên **không được sửa trực tiếp số liệu trong khối AI** (`appraisalSection`) để bảo toàn nguồn gốc dữ liệu. Chuyên viên chỉ có thể: thêm/sửa các đoạn văn bản tự do xung quanh, kéo thả đổi thứ tự khối, ẩn/hiện khối AI, yêu cầu sinh lại, hoặc vô hiệu hóa từng field kèm lý do.
  * Mọi nội dung chưa bấm **Lưu** được tự động giữ bản nháp trong `localStorage` mỗi `500ms`.
* **Gộp 3 chiều (3-way merge) khi lưu (`PUT /pages/{page_id}`):**
  * Client gửi `base_version_no` (phiên bản gốc lúc mở) và `doc` hiện tại.
  * Backend khóa transaction theo `(workspace_id, page_id)` và so sánh 3 bản ở cấp **khối cao nhất (`blockId`)**: `base` (bản gốc), `theirs` (bản mới nhất trên server), `mine` (bản gửi lên).
  * Khối AI không bao giờ xung đột nội dung (chỉ xét ẩn/hiện và vị trí).
  * Nếu 2 chuyên viên cùng sửa khác nhau trên cùng một khối text: backend **không ghi đè**, trả `saved = false` kèm danh sách `conflicts` (kèm tên người sửa và thời điểm). Frontend bật `ConflictDialog` để chuyên viên chọn giữ bản của mình (`MINE`) hay đồng nghiệp (`THEIRS`), rồi gửi lại kèm `resolutions`.
* **Chế độ Chỉ đọc (`read_only`):** Khi hồ sơ không còn ở trạng thái `READY` (ví dụ đã `CLOSED`), toàn bộ trình soạn thảo, nút sinh lại, vô hiệu hóa field, cập nhật trang đều bị khóa.

### 3.4. Nhãn cảnh báo & Kiểm soát chất lượng tính lúc đọc
Files: `backend/app/modules/appraisal/services/page_read_service.py`, `backend/app/modules/appraisal/services/generation_service.py`

| Nhãn / Cờ | Cấp độ | Điều kiện kích hoạt | Ý nghĩa & Hành động |
|---|---|---|---|
| `STALE` (*Đã cũ*) | Section | `source_fingerprint` của hồ sơ hiện tại khác lúc sinh | Tài liệu hồ sơ đã thay đổi. Bấm **Cập nhật trang** (`POST /pages/{id}/refresh`) sẽ chỉ xếp hàng sinh lại các section có nhãn `STALE`. |
| `TEMPLATE_CHANGED` | Section | Định nghĩa field hiện tại khác ảnh chụp `fields_used` | Admin đã sửa template sau lần sinh. Sinh lại để áp dụng. |
| `REMOVED_FROM_TEMPLATE` | Section | Section đã bị Admin xóa mềm khỏi template | Cho phép chuyên viên gỡ khối khỏi trang. |
| `INSUFFICIENT_EVIDENCE` | Section | Agent kết luận không đủ căn cứ | Cảnh báo chuyên viên kiểm tra thiếu tài liệu. |
| `CIC_ID_MISMATCH` | Section | MST trả về từ CIC không khớp MST hồ sơ | Cảnh báo sai lệch định danh nguồn ngoài. |
| `EXTERNAL_UNAVAILABLE` | Section | Lỗi/timeout khi gọi CIC/T24 | Cần thử sinh lại khi nguồn ngoài ổn định. |
| `SOURCE_MISMATCH` / `CITATION_DROPPED` / `FORMAT_ERROR` | Từng ô (Cell) | Số AI trích không khớp snippet nguồn, bị loại citation, hoặc sai kiểu dữ liệu | Hiện cảnh báo trực tiếp tại ô để chuyên viên đối chiếu hoặc vô hiệu hóa. |

* **Kiểm soát chỉ dẫn sinh lại (`hint`):** Khi chuyên viên nhập `hint` để sinh lại 1 section, backend chạy `IntentGateService.classify()`; nếu phát hiện `OUT_OF_SCOPE` (nằm ngoài phạm vi thẩm định), hệ thống từ chối (`422 Unprocessable Entity`).
* **Quy tắc vô hiệu hóa field (`DISABLE` / `ENABLE`):**
  * Nếu vô hiệu hóa khi section **đã có kết quả** (`generation_id != null`): chỉ có hiệu lực cho lần sinh đó; khi sinh lại, kết quả mới sẽ được bật lại (nhưng vẫn gắn cờ `previously_disabled` để nhắc chuyên viên).
  * Nếu vô hiệu hóa khi section **chưa sinh** (`generation_id == null`): coi như field không phù hợp với hồ sơ này, giữ trạng thái tắt qua mọi lần sinh sau (cho tới khi bấm bật lại).

---

## 4. Luồng chạy trong Code (End-to-End)

### 4.1. Luồng nền tự động sinh nối tiếp theo giai đoạn (Backend ↔ Worker)

```text
Workspace chuyển sang READY
  └─> page_bootstrap.enqueue_appraisal_on_ready(workspace_id)
        ├─> ensure_workspace_pages()      [gắn template active, tạo version 1 cho các trang]
        ├─> flow.build_plan() & plan_next() [lấy các section NOT_GENERATED thuộc giai đoạn đang mở]
        └─> flow.enqueue_sections()       [đẩy GenerateAppraisalPayload lên Redis, job_key = "auto"]
              │
              ▼
Worker: generate_appraisal()  [backend/app/workers/tasks/generate_appraisal.py]
  ├─> generation_service.generate_section()
  │     1. collect_system_values()        [kéo dữ liệu LOS/CIC/T24 cho field SYSTEM]
  │     2. Nếu section có field EXTRACT hoặc có instruction:
  │          - get_or_create_hidden_thread() [dùng 1 thread ẩn "Trang thẩm định" / hồ sơ]
  │          - Tạo InteractionTurn + AppraisalGeneration (cùng transaction)
  │          - Chạy Investigation Agent với ngân sách appraisal_budget()
  │          - Callback chuẩn hóa giá trị (value_normalizer) & lưu AppraisalFieldValue + Evidence
  │        Nếu chỉ có SYSTEM/FORMULA và không có instruction:
  │          - Ghi thẳng AppraisalGeneration (turn_id = NULL), không chạy AI
  │     3. Ghi AppraisalBlockEvent (GENERATE / REGENERATE)
  │
  └─> finally: flow.advance_stages(workspace_id)
        └─> Tính lại FlowPlan từ DB -> nếu giai đoạn hiện tại vừa đạt PASS,
            tự động xếp hàng các section của giai đoạn kế tiếp!
```

### 4.2. Danh sách API của chuyên viên (`appraisal_controller.py`)

Prefix: `/api/v1/workspaces/{workspace_id}/appraisal`

| Method & Endpoint | Quyền | Chức năng |
|---|---|---|
| `GET /pages` | Read | Danh sách các trang thuộc template của hồ sơ (đã lọc `HAS_COLLATERAL`), kèm tiến độ và cờ `has_labels`. |
| `GET /flow` | Read | Trả về trạng thái 4 giai đoạn (`status`, `locked`, `page_ids`, `total/done/generating/failed`, danh sách `items` kết luận). |
| `GET /pages/{page_id}` | Read | Trả `doc` TipTap mới nhất, `version_no`, map `sections` (kèm giá trị, công thức đã tính, evidence đã enrich, nhãn cảnh báo), và cờ `read_only`. |
| `PUT /pages/{page_id}` | Write | Lưu trang với cơ chế 3-way merge; trả về `version_no` mới hoặc danh sách `conflicts`. |
| `POST /generate-pending` | Write | Xếp hàng sinh các section `NOT_GENERATED` còn sót ở các giai đoạn đang mở. |
| `POST /sections/{section_id}/generate` | Write | Sinh lại 1 section (tùy chọn `hint` qua IntentGate); bị chặn nếu đang sinh hoặc giai đoạn đang khóa. |
| `POST /pages/{page_id}/refresh` | Write | Chỉ xếp hàng sinh lại các section mang nhãn `STALE` trên trang hiện tại. |
| `POST /fields/{field_id}/disable` | Write | Vô hiệu hóa 1 field kèm `reasons` + `comment` (ghi audit event). |
| `POST /fields/{field_id}/enable` | Write | Bật lại field đã vô hiệu hóa (ghi audit event). |
| `GET /history` | Read | Đọc nhật ký `AppraisalBlockEvent` (lọc theo trang, khối, user, phân trang `before`). |
| `GET /generations/{generation_id}` | Read | Xem lại dữ liệu chi tiết của một lần sinh cũ trong lịch sử. |

### 4.3. Luồng hiển thị & tương tác trên Frontend (`frontend/user-app`)

File điều phối trung tâm: `frontend/user-app/src/pages/workspaces/appraisal.tsx`

```text
WorkspaceAppraisalPage (tự thu gọn WorkspaceSidebar ngoài để nhường diện tích)
  └── AppraisalContent
        ├── Query 1: GET /appraisal/pages  (poll 8s) -> tab các trang trong activeStage
        ├── Query 2: GET /appraisal/flow   (poll 8s) -> dữ liệu 4 giai đoạn
        │     ├── StageRail.tsx   : thanh dọc 4 bước + nút "In" (tải toàn bộ trang đã mở,
        │     │                     trộn bản nháp localStorage chưa lưu, render AppraisalPrintDocument)
        │     └── StagePanel.tsx  : banner kết luận giai đoạn (mở rộng để nhảy thẳng tới section lỗi)
        │                           + nút "Sinh X mục còn thiếu"
        ├── Query 3: useAppraisalPage.ts -> GET /appraisal/pages/{pageId}
        │     (CHỈ chạy khi !activeStage.locked; tự poll 4s khi có section GENERATING hoặc vừa bấm sinh lại)
        │     └── AppraisalEditor.tsx (TipTap)
        │           ├── AppraisalSectionNodeView / AppraisalSectionBlock
        │           │     ├── SectionTable & CellValue (hiển thị giá trị, cờ lỗi, citation)
        │           │     ├── CommentaryBlock (đoạn nhận xét AI + evidence chưa trích ở bảng)
        │           │     └── Action: Sinh lại (RegenerateModal) / Vô hiệu hóa (DisableFieldModal)
        │           └── Lưu / Ctrl+S -> PUT /pages/{pageId} -> ConflictDialog (nếu có xung đột)
        └── Công cụ phụ trợ:
              ├── HistoryPanel.tsx      : xem nhật ký thao tác & đối chiếu lần sinh cũ
              ├── WorkspaceSidePanel    : mở trực tiếp tài liệu gốc / trang PDF tại đúng trích dẫn
              └── AskWidget.tsx         : bôi đen text -> hỏi nhanh AI -> nút "Đưa vào tờ trình"
                                          chèn câu trả lời ngay sau khối AI tương ứng
```

---

## 5. Gợi ý trả lời nhanh khi bảo vệ / thuyết trình (FAQ)

1. **Tại sao phải chia 4 giai đoạn có khóa mà không sinh hết 1 lượt?**
   * *Nghiệp vụ:* Đúng quy trình thẩm định tín dụng thực tế — nếu hồ sơ chưa đủ pháp lý hoặc khách hàng dính nợ xấu nhóm 3–5 (sàng lọc sơ bộ không đạt) thì không lãng phí nguồn lực thẩm định chi tiết.
   * *Kỹ thuật:* Giảm tải LLM/token, tránh sinh thừa các section tài chính/phương án nặng khi hồ sơ bị loại từ sớm.
2. **Nếu AI chấm sai ở bước Sàng lọc làm khóa bước sau thì chuyên viên làm sao đi tiếp?**
   * Chuyên viên không bị "kẹt cứng": có thể bấm **Vô hiệu hóa** ô `Kết luận sàng lọc` (hoặc nhóm nợ CIC) và bắt buộc ghi rõ lý do + nhận xét. Hệ thống ghi nhận dấu vết kiểm toán (audit log) ai đã bỏ qua kết luận AI và mở khóa giai đoạn tiếp theo.
3. **Tại sao không cho chuyên viên sửa trực tiếp số liệu trong bảng AI?**
   * Để giữ nguyên tính trung thực và khả năng truy xuất nguồn gốc (mỗi số liệu AI đều gắn `evidence_id` trỏ về tài liệu gốc). Nếu số liệu sai, chuyên viên có 3 đường sạch: (1) sinh lại kèm `hint`, (2) vô hiệu hóa ô sai kèm lý do, hoặc (3) viết đính chính ở khối văn bản ngay dưới khối AI (ghi rõ ai viết).
4. **Hai chuyên viên cùng mở và sửa một trang thẩm định thì có bị mất bài không?**
   * Không. Backend dùng cơ chế **gộp 3 chiều (3-way merge)** theo từng `blockId` dựa trên `base_version_no`. Nếu sửa 2 đoạn khác nhau hệ thống tự gộp; nếu sửa trùng 1 đoạn hệ thống trả về `ConflictDialog` để chuyên viên tự chọn giữ bản nào.
