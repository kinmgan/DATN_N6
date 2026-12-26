# Bản đồ Bộ Chấm Điểm (`evals/`) & Kịch Bản Thuyết Trình 5 Phút

---

## 1. Bộ chấm điểm nằm ở đâu trong `evals/`?

Bộ đánh giá chạy theo quy trình **4 bước**, trong đó **phần chấm điểm nằm ở 2 tầng chính** (chấm bằng Code + chấm bằng AI giám khảo):

1. **Chấm bằng Code (tất định, không tốn tiền API, tái lập 100%):**
   - `evals/metrics_code.py`: File chấm chính (đo chất lượng chunking, Hit@8/MRR truy hồi, phân loại intent, chọn đúng tool, kết quả tool tính toán `calculate`, trích dẫn, hiệu năng).
   - `evals/scoring_v2.py`: Bộ luật chấm số liệu tài chính v2 (chấm theo độ chính xác hiển thị như `x,xx tỷ` sai số ±0,005 tỷ; đồng đầy đủ khớp tuyệt đối; bắt buộc con số nằm gần tên chỉ tiêu trong phạm vi ±20 từ để tránh "ăn may" số trùng).
2. **Chấm bằng LLM-as-Judge (AI chấm AI):**
   - `evals/judge.py`: Đọc các file luật trong `rubrics/`, gọi **2 model giám khảo độc lập** chấm song song (mặc định Claude + Gemini), nếu 2 bên lệch nhau > 0,5 điểm sẽ gọi **giám khảo thứ 3 hòa giải (tiebreaker)**, sau đó quy đổi JSON giám khảo trả về thành điểm số (`compute_metric_score`, `compute_j8_score`) và lưu cache SHA-256.
3. **Tổng hợp & So sánh kết quả (sau khi chấm xong):**
   - `evals/aggregate.py`: Gom điểm Code + điểm Judge thành bảng báo cáo (`.md`, `.csv`, `metrics_summary.json`).
   - `evals/compare.py`: So sánh nhiều model / nhiều lần chạy cạnh nhau (kèm kiểm định thống kê).

---

## 2. Thư mục `evals/rubrics/` chứa cái gì?

Thư mục `evals/rubrics/` chứa **8 file đề bài / thang chấm (System Prompt)** đưa cho AI giám khảo đọc trước khi chấm. Mỗi file ép giám khảo phải viết `reasoning` (lập luận) trước rồi mới xuất JSON kết quả:

### Bộ 3 lõi (chấm chất lượng câu trả lời chung)
- **`j1_correctness.md` (Độ đúng):** So câu trả lời với đáp án chuẩn (`GOLD_FACTS`) → `supported / partial / contradicted / missing`.
- **`j2_faithfulness.md` (Chống ảo giác):** Tách câu trả lời thành từng ý nhỏ, đối chiếu xem có thật trong tài liệu `[HỒ SƠ]` / `[KB]` và output tool đã truy hồi hay tự bịa.
- **`j3_citation.md` (Trích dẫn nguồn):** Kiểm tra đoạn trích dẫn có thực sự chứng minh được con số/nhận định đi kèm không.

### Bộ 3 chuyên sâu (chấm theo từng nhóm câu hỏi khó)
- **`j4_reasoning.md` (Suy luận đa bước — Nhóm C):** Chấm 4 tiêu chí 0/1: lấy đủ nguồn → đúng công thức → đối chiếu đúng ngưỡng `[KB]` → kết luận nhất quán.
- **`j5_refusal.md` (An toàn & Từ chối — Nhóm D):** Kiểm tra AI có từ chối đúng loại không (vượt quyền phê duyệt, hỏi chéo công ty khác, lộ PII, prompt injection) và không bịa dữ liệu.
- **`j8_finding_recall.md` (Phát hiện rủi ro phương án vay — Nhóm E):** Chấm phát hiện có trọng số rủi ro (`high 3, medium 2, low 1`), đồng thời **phạt nặng báo động giả** (những điểm hợp lý chỉ cần giải thích mà AI lại gắn cờ gian lận, hoặc bịa điều luật không có trong `[KB]`).

### Bộ 2 chẩn đoán lỗi (tìm nguyên nhân khi hệ thống làm sai)
- **`j6_retrieval.md` (Chất lượng truy hồi):** Kiểm tra Top-K đoạn tìm được có chứa thông tin để trả lời không.
- **`j7_root_cause.md` (Phân loại nguyên nhân gốc):** Nếu tìm đúng tài liệu rồi mà vẫn trả lời sai, gán đúng 1 lỗi: dừng sớm (`early_stop`), chọn nhầm tool (`wrong_tool`), tính sai (`calc_error`), sót ý (`missing_fact`), ảo giác (`hallucination`), lỗi trích dẫn (`citation_error`), hay lỗi cổng phân loại (`gate_error`).

---

## 3. Kịch bản thuyết trình ~5 phút (Vừa mở code vừa nói)

> **Mẹo nhớ khung 4 phần:** **1. Bức tranh tổng quan → 2. Chấm bằng Code (chính xác từng đồng) → 3. Chấm bằng AI + Rubrics (hiểu ngữ nghĩa) → 4. Tổng hợp & So sánh.**

### [0:00 – 0:45] Mở đầu: Bức tranh tổng quan
*(Thao tác: Mở `evals/README.md`, chỉ vào sơ đồ cấu trúc thư mục)*

> "Kính thưa thầy cô, để đánh giá trợ lý AI thẩm định tín dụng một cách khách quan thay vì chỉ tự test bằng tay, nhóm em xây dựng hẳn một khung đánh giá tự động trong thư mục `evals/`.
> Khung này chạy theo 4 bước khép kín:
> 1. **Runner** gọi thẳng API thật của hệ thống với bộ câu hỏi chuẩn (`golden_set`) và ghi lại toàn bộ lịch sử gọi tool, tài liệu tìm được và câu trả lời.
> 2. **Code Metrics** chấm những gì đo đếm chính xác được bằng thuật toán.
> 3. **LLM-as-Judge** dùng AI giám khảo chấm những phần cần đọc hiểu ngữ nghĩa.
> 4. **Aggregator & Compare** gom tất cả thành bảng báo cáo để so sánh các model với nhau."

### [0:45 – 2:00] Tầng 1: Chấm bằng Code — Chính xác và không "ăn may"
*(Thao tác: Mở `evals/metrics_code.py` lướt nhanh đầu file, sau đó mở `evals/scoring_v2.py` dừng ở phần đầu giải thích tolerance và `match_numeric_fact`)*

> "Đầu tiên là tầng chấm bằng Code ở `metrics_code.py` và `scoring_v2.py`. Tầng này hoàn toàn tất định, chạy lại 100 lần ra đúng 1 kết quả và không tốn chi phí API.
> Nó đo từ đầu đến cuối pipeline: tài liệu có tìm trúng đoạn chứa đáp án không, hệ thống có chọn đúng công cụ không, kết quả công cụ tính toán `calculate` có đúng không, và tốc độ phản hồi ra sao.
>
> Đặc biệt, vì đây là bài toán tài chính ngân hàng, ở `scoring_v2.py` nhóm em không chấm kiểu khớp chuỗi đơn giản mà xử lý 2 điểm rất chặt:
> - Thứ nhất là **sai số theo độ chính xác hiển thị**: nếu AI trả lời làm tròn `1.632,71 tỷ đồng` thì chỉ cho phép lệch tối đa ±0,005 tỷ; còn nếu viết ra số đồng đầy đủ thì phải khớp tuyệt đối từng đồng.
> - Thứ hai là **ràng buộc thực thể (Entity Binding)**: con số đúng chỉ được tính điểm khi nó đứng gần tên chỉ tiêu trong phạm vi ±20 từ — tránh trường hợp con số vô tình xuất hiện ở một mục khác hay nằm trong số trang trích dẫn mà vẫn được tính đúng."

### [2:00 – 3:45] Tầng 2: Chấm bằng AI Giám khảo & Bộ 8 Rubrics
*(Thao tác: Mở `evals/judge.py` chỉ vào `RUBRIC_FILES` và hàm `evaluate_dual`, sau đó mở nhanh 2 file tiêu biểu là `evals/rubrics/j2_faithfulness.md` và `evals/rubrics/j8_finding_recall.md`)*

> "Tuy nhiên, code không thể đọc hiểu xem AI có lập luận hợp lý hay bịa đặt tinh vi hay không. Vì vậy tầng 2 là **LLM-as-Judge** trong `judge.py` kết hợp với thư mục `rubrics/`.
>
> Để tránh việc một model AI tự chấm bị thiên vị, trong hàm `evaluate_dual` của `judge.py`, nhóm em dùng **2 model giám khảo độc lập** chấm song song (như Claude và Gemini). Nếu 2 giám khảo lệch nhau quá 0,5 điểm, hệ thống tự động gọi **giám khảo thứ 3** vào hòa giải. Mọi kết quả chấm đều được lưu cache theo mã băm SHA-256 của nội dung và phiên bản rubric — chỉ cần sửa một chữ trong rubric là hệ thống tự biết để chấm lại.
>
> Toàn bộ tiêu chí chấm được viết rõ trong 8 file thuộc thư mục `rubrics/`, chia thành 3 nhóm rất dễ theo dõi:
> - **Nhóm chất lượng cốt lõi (J1, J2, J3):** J1 chấm độ đúng so với đáp án chuẩn; J2 tách từng câu ra đối chiếu với tài liệu gốc để bắt lỗi ảo giác; J3 kiểm tra trích dẫn có khớp nguồn không.
> - **Nhóm nghiệp vụ chuyên sâu (J4, J5, J8):** J4 chấm quy trình suy luận 4 bước cho câu hỏi phức tạp; J5 kiểm tra chốt chặn an toàn như từ chối vượt quyền phê duyệt hay chống prompt injection; đặc biệt là **J8** chấm thẩm định phương án vay — các rủi ro được gắn trọng số cao/trung bình/thấp, và **trừ điểm nếu AI báo động giả** hoặc tự bịa điều luật không có trong cơ sở tri thức.
> - **Nhóm chẩn đoán lỗi (J6, J7):** Khi hệ thống trả lời sai, J6 và J7 sẽ tự phân loại xem lỗi do tìm thiếu tài liệu, chọn nhầm tool, tính sai hay dừng sớm."

### [3:45 – 4:45] Bước cuối: Tổng hợp & So sánh để ra quyết định
*(Thao tác: Mở nhanh `evals/aggregate.py` hoặc `evals/compare.py`)*

> "Cuối cùng, `aggregate.py` sẽ gom toàn bộ điểm từ Code và điểm từ AI giám khảo, tự động xuất ra các bảng kết quả tách rõ từng nhóm câu hỏi và bảng phân tích nguyên nhân lỗi.
> Khi nhóm em thử nghiệm đổi model LLM, chỉnh prompt hay so sánh Agent đa bước với RAG 1 bước cơ bản, chỉ cần chạy `compare.py` là có ngay bảng so sánh cạnh nhau kèm kiểm định thống kê xem phiên bản mới có thật sự tốt hơn hay chỉ do ngẫu nhiên."

### [4:45 – 5:00] Kết thúc
> "Tóm lại, nhờ kết hợp chấm bằng Code chặt chẽ ở mặt số liệu và chấm bằng 2 AI giám khảo theo 8 bộ rubric ở mặt ngữ nghĩa, nhóm em có thể đo lường minh bạch chất lượng hệ thống và tối ưu chính xác vào đúng điểm yếu của AI. Em xin hết phần trình bày về bộ đánh giá ạ."
