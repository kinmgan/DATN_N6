---
doc_id: M05_Playbook_XuLy_MauThuan_va_Proposal
title: "Playbook Xử lý Thiếu/Mâu thuẫn Chứng từ & Chuẩn Viết Credit Proposal"
authority_level: METHODOLOGY
pillar:
  - LEGAL
  - FINANCIAL
  - EXPOSURE
  - BUSINESS_PLAN
  - COLLATERAL
stages:
  - S1
  - S11
  - S12
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - P01_DemoBank_Credit_Policy
  - P02_DemoBank_Collateral_Policy
---

# M05 — Playbook Xử lý Thiếu/Mâu thuẫn & Chuẩn Credit Proposal (S1, S11, S12)

> **Lưu ý thẩm quyền (`METHODOLOGY`):** Chuẩn hóa cách Agent xử lý khoảng trống dữ liệu, mâu thuẫn chứng từ và cấu trúc lập luận khi viết nhận định / tờ trình, bám sát `docs/KHUNG_NGHIEP_VU_CREDIT_ANALYST_TU_ONBOARD_DEN_PROPOSAL.md`.

## 1. Bảng quy tắc xử lý thiếu và mâu thuẫn chứng từ

<!-- Chuẩn hóa từ §7 file KHUNG_NGHIEP_VU — không nhảy cóc sang nhãn PASS/FAIL -->

| Tình huống | Nhãn trạng thái chuẩn | Hành động của Analyst / Agent |
|---|---|---|
| Thiếu file cốt lõi khiến không thể xác minh | `PENDING_DOCUMENT` | Nêu rõ mã hồ sơ thiếu, lý do cần, ai cung cấp; tạm dừng kết luận nhánh chịu ảnh hưởng |
| Có file nhưng sai kỳ, sai pháp nhân, scan mờ không đọc được | `SOURCE_UNFIT` | Ghi locator file lỗi, yêu cầu bản gốc hợp lệ; cấm trích số từ file sai |
| Hai nguồn lệch số nhưng giải thích được bằng mốc thời gian / phạm vi / chứng từ | `EXPLAINED_DIFFERENCE` | Trình bày bảng điều chỉnh và dẫn chứng từ giải thích |
| Hai nguồn lệch số nhưng chưa có chứng từ giải thích | `UNEXPLAINED_DIFFERENCE` | Đưa vào gap log / câu hỏi chất vấn RM & khách hàng |
| Không rõ phiên bản luật/policy hoặc thiếu ngưỡng nội bộ áp dụng | `RULE_UNVERIFIED` | Hoãn kết luận ngưỡng, nêu rõ quy định cần xác nhận; cấm tự bịa ngưỡng |
| Dữ liệu/mục đích đáng nghi nhưng chưa đủ bằng chứng kết luận | Nhận định có điều kiện | Yêu cầu bổ sung chứng từ/khảo sát; **không tự gán nhãn "gian lận/fraud"** |

## 2. Chuẩn viết nhận định 6 lớp (Evidence-Grounded Reasoning)

<!-- Chuẩn tối thiểu từ §6.1 file KHUNG_NGHIEP_VU:
1. Câu hỏi (Question)
2. Dữ kiện (Facts — kèm đơn vị, kỳ, phạm vi, as-of date)
3. Đối chiếu (Reconciliation — so sánh giữa các nguồn & với luật/policy)
4. Đánh giá (Assessment — tách biệt dữ kiện, giả định và nhận định)
5. Hành động / Kiến nghị (Action — yêu cầu bổ sung, điều kiện trước/sau giải ngân, escalate)
6. Nguồn truy ngược (Locator — ID file, trang/bảng/dòng, mã điều luật hoặc mã policy)
-->

## 3. Nguyên tắc tách bạch 4 loại căn cứ trong lập luận

<!-- Không bao giờ tráo vị trí 4 thứ này:
1. Case Evidence (chứng minh sự kiện thực tế của hồ sơ)
2. Statutory Law / Internal Policy (căn cứ quy định/ngưỡng áp dụng)
3. Calculation (phép tính có công thức và đầu vào tái lập được)
4. Analyst Judgment (nhận định/kiến nghị có điều kiện, chưa phải quyết định phê duyệt)
-->

## 4. Cấu trúc Credit Proposal tham chiếu (17 mục)

<!-- Điền tóm tắt yêu cầu đầu ra cho 17 mục tờ trình từ §6 file KHUNG_NGHIEP_VU để Agent tổng hợp nhất quán:
1. Customer | 2. Ownership / Related parties | 3. Business overview | 4. Industry
5. Historical financials | 6. Financial analysis | 7. Existing banking relationships | 8. Requested facility
9. Purpose of borrowing | 10. Repayment source | 11. Collateral | 12. Credit exposure
13. Risk rating | 14. Key risks | 15. Mitigants | 16. Covenants / conditions | 17. Recommendation
-->
