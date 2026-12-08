---
doc_id: R02_Banking_Glossary_and_Source_Semantics
title: "Từ điển Thuật ngữ Ngân hàng VN & Ngữ nghĩa / Giới hạn Nguồn Dữ liệu"
authority_level: REFERENCE_SCHEMA
pillar:
  - LEGAL
  - FINANCIAL
  - EXPOSURE
  - BUSINESS_PLAN
  - COLLATERAL
stages:
  - S1
  - S2
  - S3
  - S4
  - S5
  - S6
  - S7
  - S8
  - S9
  - S10
  - S11
effective_date: "2026-01-01"
status: EFFECTIVE
related_docs:
  - M02_Playbook_CIC_va_Exposure
  - M03_Playbook_PhanTich_BCTC
  - P01_DemoBank_Credit_Policy
---

# R02 — Từ điển Thuật ngữ & Ngữ nghĩa Nguồn Dữ liệu

> **Mục đích:** Chuẩn hóa từ viết tắt chuyên ngành tín dụng ngân hàng Việt Nam và làm rõ đặc tính, phạm vi, độ trễ của từng nguồn dữ liệu để Agent không hiểu sai hoặc suy diễn quá phạm vi của nguồn.

## 1. Từ điển thuật ngữ & viết tắt ngân hàng Việt Nam

| Viết tắt | Nghĩa đầy đủ | Giải thích ngắn |
|---|---|---|
| **KHDN** | Khách hàng doanh nghiệp | Phân khúc doanh nghiệp (SME, Mid-corp, Large-corp) |
| **RM** | Relationship Manager | Chuyên viên quan hệ khách hàng (tiếp nhận, thu thập hồ sơ ban đầu) |
| **HMTD** | Hạn mức tín dụng | Mức dư nợ tối đa được duy trì trong thời hạn nhất định (thường 12 tháng) |
| **VLĐ** | Vốn lưu động | Nhu cầu vốn ngắn hạn cho chu kỳ SXKD |
| **TSBĐ** | Tài sản bảo đảm | Tài sản thế chấp/cầm cố đảm bảo nghĩa vụ trả nợ |
| **LTV** | Loan-to-Value | Tỷ lệ dư nợ tối đa trên giá trị định giá TSBĐ |
| **DSCR** | Debt Service Coverage Ratio | Tỷ số khả năng trả nợ (dòng tiền sẵn sàng trả nợ / tổng gốc + lãi đến hạn) |
| **ICR** | Interest Coverage Ratio | Tỷ số khả năng thanh toán lãi vay (EBIT / Chi phí lãi vay) |
| **CCC** | Cash Conversion Cycle | Chu kỳ chuyển đổi tiền mặt (`DSO + DIO − DPO`) |
| **L/C** | Letter of Credit | Thư tín dụng (nghĩa vụ ngoại bảng / cam kết thanh toán) |
| **UPAS L/C** | Usance Payable At Sight L/C | L/C trả chậm nhưng ngân hàng thanh toán ngay cho người bán |
| **LOS / CLOS** | Loan Origination System | Hệ thống khởi tạo và luân chuyển hồ sơ phê duyệt tín dụng |
| **DMS / ECM** | Document Management System | Kho lưu trữ tài liệu gốc chính thức của hồ sơ |
| **Core / T24** | Core Banking System | Hệ thống ngân hàng lõi quản lý tài khoản, dư nợ, hạn mức nội bộ |
| **CIC** | Credit Information Center | Trung tâm Thông tin Tín dụng Quốc gia Việt Nam |

<!-- Bổ sung thêm các thuật ngữ gặp trong giáo trình / hồ sơ thực tế -->

## 2. Đặc tính, phạm vi & giới hạn của từng nguồn dữ liệu

<!-- Bổ sung chi tiết từ §4 file KHUNG_NGHIEP_VU và giáo trình -->

| Nguồn dữ liệu | Trả lời được câu hỏi gì | Giới hạn / Bẫy cần tránh |
|---|---|---|
| **Báo cáo CIC (X01)** | Dư nợ, nhóm nợ, lịch sử quá hạn, TSBĐ ghi nhận tại các TCTD | Có độ trễ cập nhật so với ngày thực tế; cần ghép đúng mã định danh; không tự động bao gồm nợ vay ngoài hệ thống TCTD (nợ cá nhân, nhà cung cấp, một số loại trái phiếu) |
| **Core Banking (X02)** | Dư nợ, hạn mức, bảo lãnh, L/C và dòng tiền **tại nội bộ ngân hàng mình** | Không đại diện cho toàn bộ nghĩa vụ tín dụng tại các TCTD khác |
| **BCTC riêng lẻ vs Hợp nhất (F01)** | Tình hình tài chính của riêng pháp nhân vay vs cả tập đoàn mẹ–con | **Không dùng BCTC hợp nhất để đánh đồng nghĩa vụ nợ/tài sản của riêng công ty mẹ hoặc công ty con**; số liệu chốt tại ngày kết thúc kỳ, có độ trễ so với ngày thẩm định |
| **Tờ khai thuế GTGT / TNDN (F02)** | Doanh thu xuất hóa đơn, thuế đầu vào/đầu ra, lợi nhuận tính thuế | Khác biệt thời điểm ghi nhận với kế toán (VAS); không mặc định chênh lệch với BCTC là gian lận |
| **Sao kê tài khoản (F04)** | Luồng tiền thực thu/chi qua ngân hàng và đối tác giao dịch | **Không đánh đồng mọi khoản ghi có (credit) là doanh thu** — phải loại trừ giải ngân vay, chuyển tiền nội bộ giữa các tài khoản cùng chủ, góp vốn, thu hộ |
| **LOS Application (A02)** | Thông tin đề nghị vay, phiên bản điều chỉnh, lịch sử giao việc | Application chỉ là đề nghị, không xác nhận khoản vay đã được giải ngân hay dư nợ thực tế |
