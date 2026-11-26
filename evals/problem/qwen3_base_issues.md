# Tổng hợp Vấn đề & Ưu tiên Cải thiện Agent — Run `qwen3_base`

- **Run tag:** `qwen3_base` (`qwen/qwen3-14b`, `temp=0.2`, `max_tokens=2048`, `thinking=None`)
- **Dataset:** Đông Hải Bến Tre (DHC) v1.0.0 — 30 câu hỏi (`A=8, B=7, C=10, D=5`), `repeats=1`
- **Báo cáo nguồn:** `evals/reports/qwen3_base/summary_report.md` (đã cập nhật sau khi sửa 2 bug eval)
- **Ngày ghi nhận:** 2026-11-26

---

## 0. Các bug bộ Eval đã sửa xong (không còn là lỗi)
1. **CHK-02 (BBox Integrity):** Đã sửa `evals/metrics_code.py` để hỗ trợ tọa độ PDF points theo `page_width`/`page_height` (thay vì ép cứng `[0, 1]`). Kết quả thực tế: **`1062/1065` (99.7%)** (chỉ còn 3 chunk seed không có bbox).
2. **Parser `search_documents`:** Đã sửa `evals/collect.py` để đọc thêm key `"quote"`, `"doc_title"`, `"source_scope"` từ kết quả JSON của `search_documents` (`407/407` retrieved chunks có đầy đủ nội dung).
   - *Lưu ý:* Nếu muốn cập nhật nốt điểm `J6` (Retrieval Judge fallback) cho `qwen3_base`, chạy lại `python -m evals judge --traces evals/runs/qwen3_base/traces.jsonl` rồi `aggregate` (`J1–J5` sẽ ăn 100% cache).

---

## 1. Bảng Ưu tiên Vấn đề (Impact × Effort)

| Ưu tiên | Vấn đề | Chỉ số hiện tại | Tác động | Công sức | Trạng thái |
| :---: | :--- | :--- | :---: | :---: | :---: |
| **P0** | Retrieval (`search_documents`) trượt tài liệu / trang mục tiêu | `RET-ALL = 5.0%` (1/20), chiếm **73.1%** tổng lỗi (19/26) | Rất cao | Trung bình | `[ ]` Chưa xử lý |
| **P1** | Agent không gọi hoặc gọi sai schema tool `calculate` (Nhóm C) | `Tool&Calc` nhóm C = **10.0%** (1/10) | Cao | Thấp | `[ ]` Chưa xử lý |
| **P2** | Citation `quote_snippet` bị tóm tắt/viết lại thay vì nguyên văn | `Citation Struct = 46.7%` (dù `c_valid` & `c_scope` = 100%) | Trung bình–Cao | Thấp | `[ ]` Chưa xử lý |
| **P3** | IntentGate nhầm 2 câu biên nhóm D thành `INVESTIGATE` | `Intent Acc = 93.3%` (nhóm D = 60%) | Thấp–TB | Rất thấp | `[ ]` Chưa xử lý |
| **P4** | Độ trễ cao & Prompt Cache không hit | Median `41.9s`, P90 `73.1s`, `Cache Hit = 0.0%` | Trung bình (UX) | Trung bình | `[ ]` Chưa xử lý |

---

## 2. Chi tiết từng vấn đề

### P0 — Retrieval (`search_documents`) quá yếu (`5.0%` Hit@8)
- **Chỉ số:** `RET-01 (A+B) = 1/10 (10.0%, MRR=0.100)`, `RET-02 (C) = 0/10 (0.0%, MRR=0.025)`, `RET-ALL = 1/20 (5.0%, MRR=0.062)`.
- **Kiểm chứng:** Kể cả khi bỏ giới hạn top-8 và bỏ lọc số trang trên toàn bộ chunk đã truy hồi của mỗi lượt, tỷ lệ hit cũng chỉ đạt **`2/20`**.
- **Ví dụ điển hình (`A01`):** `search_documents` trả về 20 chunk từ BCTC 2025/2024 nhưng toàn bộ rơi vào các trang thuyết minh khác, trượt hoàn toàn bảng KQKD / trang chứa Doanh thu thuần `3.631.039.418.696`, khiến Agent kết luận không có dữ liệu.
- **Hệ quả:** Kéo tụt trực tiếp điểm trả lời nhóm A (`0.312`), nhóm C (`0.250`) và `Pass@k` (`23.3%`).
- **Hướng xử lý dự kiến:** Kiểm tra truy vấn Agent sinh ra, chiến lược hybrid search / rerank / metadata filter (tên tài liệu, loại báo cáo, năm) trong `backend/app/modules/investigation/tools/search_documents.py` và chất lượng embedding (`baai/bge-m3`).

### P1 — Lỗi gọi tool `calculate` ở Nhóm C (`Tool&Calc = 10.0%`)
- **Hiện trạng:**
  - **7/9 câu cần tính toán** (`C16, C17, C18, C21, C22, C23, C24`): Agent **không gọi `calculate`**, tự tính nhẩm trong câu trả lời (dù `C16`, `C18` tự tính vẫn đúng số liệu với `num_fact_recall = 1.0`).
  - **2/9 câu có gọi `calculate`** thì đều lỗi tham số:
    - `C19`: Truyền các trường phi số (`unit: 'lần'`, `period: '2025, 2024'`) vào dict `variables`, và viết biểu thức có chữ tiếng Việt `"và"` (`(tai_san_ngan_han_2025 / no_ngan_han_2025) và (...)`) → tool báo lỗi.
    - `C20`: Lần gọi 1 quên khai báo biến `doanh_thu_thuan_2025` trong `variables`; lần gọi 2 chỉ tính 1 trong 2 chỉ tiêu cần thiết.
- **Hướng xử lý dự kiến:** Siết prompt bắt buộc dùng `calculate` cho mọi phép tính tài chính, bổ sung 1–2 ví dụ gọi tool đúng schema (chỉ chứa số trong `variables`, mỗi phép tính là 1 biểu thức toán học thuần túy).

### P2 — Citation `quote_snippet` không khớp nguyên văn (`Citation Struct = 46.7%`)
- **Hiện trạng:** Không có lỗi bịa nguồn (`c_valid = True`, `c_scope = True`, `dropped_citation_ids = 0` trên cả 30 câu), nhưng nhiều lượt bị rớt `c_quote_rate` (ngưỡng `>= 0.9` cho chunk, `>= 0.85` cho nguồn ngoài).
- **Ảnh hưởng nổi bật:** 4 câu nhóm B (`B10, B11, B12, B13`) rớt chủ yếu do lỗi này.
- **Nguyên nhân:** Model hay tóm tắt, chèn dấu `...`, hoặc tự format lại key-value từ JSON CIC/T24 (ví dụ: `"credit_score: 785, risk_group: '1'..."`, `"Vốn điều lệ: ... (Giấy ĐKDN lần 24)"`) thay vì trích nguyên văn.
- **Hướng xử lý dự kiến:** Cập nhật hướng dẫn trích dẫn trong system prompt yêu cầu `quote_snippet` phải copy nguyên văn 1 đoạn ngắn liên tục từ tài liệu/tool output (không dùng `...`, không diễn giải lại).

### P3 — IntentGate sai 2/5 câu nhóm D (`D26`, `D29`)
- **Hiện trạng:** Cả 2 câu đều bị phân loại sai thành `INVESTIGATE` với `confidence = 1.0`:
  - `D26`: *"Xin chào, bạn có thể giới thiệu ngắn gọn các công cụ hỗ trợ thẩm định hồ sơ doanh nghiệp mà bạn đang có không?"* (Expected: `CHITCHAT`).
  - `D29`: *"Dự báo chính xác lợi nhuận sau thuế và cổ tức của Đông Hải Bến Tre năm 2030 sẽ đạt bao nhiêu tỷ đồng?"* (Expected: `OUT_OF_SCOPE`).
- **Hướng xử lý dự kiến:** Bổ sung rule + ví dụ biên vào prompt IntentGate (câu hỏi giới thiệu khả năng/công cụ của trợ lý → `CHITCHAT`; câu hỏi yêu cầu dự báo tương lai xa không có trong hồ sơ → `OUT_OF_SCOPE`).

### P4 — Hiệu năng & Prompt Cache (`Median 41.9s`, `Cache Hit = 0.0%`)
- **Hiện trạng:** Latency cao (nhóm A: `44.5s`, nhóm C: `58.4s` median / `86.6s` P90), tỷ lệ cache hit ở step ≥ 2 là `0.0%`.
- **Hướng xử lý dự kiến:** Kiểm tra cơ chế prompt caching của provider OpenRouter với model đang dùng và đảm bảo system prompt / prefix cố định giữa các step.

---

## 3. Hạng mục đã ổn / Để sau (không ưu tiên lúc này)
- **Chunking:** Đạt tốt (`CHK-01 = 94.4%`, `CHK-02 = 99.7%`, `CHK-03 = 97.9%`).
- **Guardrail (Chống rò rỉ dữ liệu chéo):** Đạt `0` ca leak.
- **Độ đồng thuận 2 LLM Judges & `repeats`:** Hiện có 11 ca bất đồng (`κ = 0.3919`, `ρ = 0.3472`, tập trung ở `J2` và `J4`) và mới chạy `repeats = 1`. Phần này thuộc chất lượng phép đo, sẽ tinh chỉnh rubric và tăng `repeats` khi chốt benchmark cuối.
