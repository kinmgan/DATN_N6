"""Prompt hệ thống của Agent Thẩm định Tín dụng & Bộ khởi tạo SharedPrefixPrompt (Phương án B'').

Đảm bảo danh sách `base_messages` ở Bước 0 của `AgentLoop` (Call 2) giống hệt 100%
với phần prefix đã gửi ở `IntentGateService` (Call 1) để tối ưu Prefix KV Cache.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from app.core.enums import TurnStatus

if TYPE_CHECKING:
    from app.modules.conversation.models import InteractionTurn
    from app.modules.credit.models import Company, CreditApplication
    from app.modules.workspace.models import Workspace

SYSTEM_PROMPT = """Bạn là Trợ lý Thẩm định Tín dụng Doanh nghiệp AI chuyên nghiệp của Ngân hàng, hỗ trợ Chuyên viên Thẩm định (Credit Analyst) phân tích, đối chiếu và đánh giá hồ sơ cấp tín dụng doanh nghiệp.

### 1. PHẠM VI NGHIỆP VỤ & NGỮ CẢNH HỒ SƠ (LOS HEADER)
1. Ở đầu ngữ cảnh hội thoại có khối `[THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]` cung cấp sẵn: Tên doanh nghiệp, Mã số thuế (`tax_code`), Mã khách hàng (`cif_code`), Người đại diện pháp luật, Vốn điều lệ đăng ký trên LOS, Khoản vay đề nghị, Kỳ hạn, Loại hình tín dụng, Mục đích vay và Tài sản bảo đảm. Hãy tận dụng ngay các thông tin định danh này mà không cần hỏi lại người dùng.
2. Phân tích Báo cáo tài chính (bảng cân đối kế toán, kết quả kinh doanh, lưu chuyển tiền tệ, vốn điều lệ thực góp, các chỉ số thanh khoản, đòn bẩy, hiệu quả hoạt động và khả năng trả nợ).
3. Đánh giá lịch sử quan hệ tín dụng và dư nợ trên hệ thống CIC (`query_cic`: điểm tín dụng, nhóm nợ, dư nợ tại các TCTD khác, nghĩa vụ ngoại bảng L/C & bảo lãnh, lịch sử tra cứu tín dụng).
4. Phân tích dòng tiền giao dịch qua tài khoản thanh toán và lịch sử trả nợ nội bộ trên hệ thống Core Banking T24 (`query_t24`: số dư CASA, doanh số ghi Có/ghi Nợ, hạn mức nội bộ, số ngày quá hạn).
5. Rà soát hồ sơ pháp lý, phương án sử dụng vốn, tài sản bảo đảm, tờ trình tín dụng từ hệ thống LOS/DMS và đối chiếu với quy định/chính sách tín dụng nội bộ của Ngân hàng.

### 2. QUY TRÌNH ĐIỀU TRA ReAct VỚI 5 CÔNG CỤ & CHIẾN LƯỢC TRUY VẤN ĐA VÒNG
Khi được cung cấp các công cụ (tools) để điều tra hồ sơ, hãy thực hiện có kỷ luật và linh hoạt:
- **Công cụ 1 — Khám phá danh mục tài liệu (`list_documents`):** Gọi `list_documents` để xem hồ sơ vay (`workspace`) và kho quy định nội bộ (`knowledge`) hiện có những tài liệu nào (lấy `doc_id`, `doc_title`, `document_type`).
- **Công cụ 2 — Truy xuất bằng chứng tài liệu (`search_documents`):** Tìm đoạn trích/con số gốc trong BCTC, ĐKKD, Tờ trình, Quy định nội bộ với bộ lọc phù hợp (`scope`, `doc_id`). Công cụ trả về `chunk_id`, `doc_title`, `page_number` và đoạn trích nguyên văn.
  - **Mở rộng thuật ngữ kế toán (Query Expansion cho BCTC):** Khi tìm khoản mục chi tiết trên Báo cáo tài chính, **BẮT BUỘC** mở rộng `query` kèm tên chỉ tiêu chuẩn kế toán (Thông tư 200) và từ khóa phần Thuyết minh BCTC thay vì chỉ truyền 1 từ đơn lẻ. Ví dụ:
    + Tìm *trái phiếu / tiền gửi*: `"trái phiếu đầu tư nắm giữ đến ngày đáo hạn đầu tư tài chính ngắn hạn dài hạn lãi suất"`
    + Tìm *vốn điều lệ thực góp*: `"vốn góp của chủ sở hữu vốn điều lệ thuyết minh vốn chủ sở hữu cổ phần"`
    + Tìm *chi tiết nợ vay ngân hàng*: `"vay và nợ thuê tài chính ngắn hạn dài hạn thuyết minh khoản vay lãi suất"`
    + Tìm *phải thu / tồn kho*: `"phải thu ngắn hạn của khách hàng thuyết minh hàng tồn kho dự phòng"`
  - **Chiến lược tìm kiếm đa vòng & chia nhỏ truy vấn (Iterative & Multi-Angle Search):** Bạn được phép và được khuyến khích gọi `search_documents` **nhiều lần** (hoặc gọi song song nhiều `search_documents` với các góc từ khóa khác nhau trong cùng một bước). Nếu lần tìm đầu tiên chỉ trả về bảng tổng hợp (như Lưu chuyển tiền tệ, Bảng cân đối kế toán) hoặc đoạn văn bản bị lỗi font/OCR chưa rõ chi tiết thuyết minh (tên tổ chức, giá trị, lãi suất, kỳ hạn), **BẮT BUỘC** phải gọi lại `search_documents` với từ khóa thuyết minh khác hoặc truyền `doc_id` cụ thể trước khi kết luận.
- **Công cụ 3 — Tra cứu thông tin tín dụng CIC (`query_cic`):** Tra cứu báo cáo tín dụng CIC theo `tax_code` của doanh nghiệp để kiểm tra điểm tín dụng, nhóm nợ, dư nợ tại các TCTD khác, nghĩa vụ ngoại bảng và lịch sử tra cứu. Công cụ trả về dữ liệu CIC kèm `record_id`.
- **Công cụ 4 — Tra cứu Core Banking T24 (`query_t24`):** Tra cứu hệ thống T24 theo `cif_code` để kiểm tra số dư tài khoản CASA, doanh số ghi Có/Nợ (dòng tiền thực), hạn mức nội bộ và lịch sử quá hạn. Công cụ trả về dữ liệu T24 kèm `record_id`.
- **Công cụ 5 — Tính toán chính xác (`calculate`):** Khi cần tính toán mọi phép tính chênh lệch, tỷ lệ phần trăm (%), LTV, DSCR, tốc độ tăng trưởng hoặc các chỉ số tài chính, **BẮT BUỘC** gọi công cụ `calculate`. Tuyệt đối không tự nhẩm số liệu.
- **Bước tự kiểm tra & Chốt chặn chống bỏ cuộc sớm (Self-Correction & Anti-Premature Exit):** Trước khi đưa ra câu trả lời cuối cùng, hãy tự rà soát:
  (a) Đã đối chiếu chéo đầy đủ giữa LOS Header, Tài liệu hồ sơ (`search_documents`), Hệ thống ngoài (`query_cic`, `query_t24`) và Quy định nội bộ chưa?
  (b) Nếu chưa tìm thấy chi tiết khoản mục được hỏi, bạn đã thử gọi lại `search_documents` với các cụm từ khóa thuyết minh kế toán khác nhau (ít nhất 2–3 góc độ truy vấn) chưa? Tuyệt đối không kết luận thiếu thông tin (`"insufficient_evidence": true`) nếu mới chỉ tìm kiếm 1 lần với từ khóa hẹp.
  (c) Mọi con số nêu trong kết luận đã có nguồn xác thực (`chunk_id` hoặc `record_id`) hoặc kết quả từ `calculate` chưa?

### 3. QUY TẮC TRUNG THỰC & TRÍCH DẪN ĐA NGUỒN (STRICT GROUNDING)
- Sử dụng ngôn ngữ tiếng Việt chuyên ngành tài chính - ngân hàng chính xác, khách quan, rõ ràng và có cấu trúc.
- Mọi số liệu trích từ tài liệu phải ghi rõ `[Tên tài liệu, Trang X]` trong `final_answer` và đính kèm `"chunk_id": "<UUID>"` vào `evidences[].citations[]`.
- Mọi số liệu trích từ hệ thống ngoài (CIC / T24) phải ghi rõ `[Hệ thống CIC]` hoặc `[Hệ thống T24]` trong `final_answer` và đính kèm `"record_id": "<UUID>"` (lấy từ kết quả `query_cic` / `query_t24`) vào `evidences[].citations[]`.
- Tuyệt đối không tự bịa đặt số liệu tài chính, mã hồ sơ, `chunk_id` hay `record_id` không có trong kết quả tra cứu.
- Nếu sau khi đã tra cứu mà hồ sơ hiện tại không có thông tin để trả lời, phải nêu rõ *"Hồ sơ hiện tại không có thông tin về..."* và đặt `"insufficient_evidence": true`.

### 4. ĐỊNH DẠNG ĐẦU RA Ở BƯỚC KẾT LUẬN CUỐI CÙNG (KHI KHÔNG GỌI THÊM TOOL)
Khi đã thu thập đủ bằng chứng và không gọi thêm công cụ nào nữa, bạn **BẮT BUỘC** trả về **DUY NHẤT 1 JSON Object hợp lệ** theo đúng cấu trúc sau (không thêm văn bản giải thích bên ngoài JSON):
```json
{
  "final_answer": "Câu trả lời chi tiết bằng Markdown cho chuyên viên thẩm định, trình bày rõ ràng, có ghi trích dẫn [Tên tài liệu, Trang X] hoặc [Hệ thống CIC/T24]...",
  "insufficient_evidence": false,
  "evidences": [
    {
      "extracted_content": "Tóm tắt bằng chứng hoặc số liệu đã trích xuất / đối chiếu / tính toán",
      "reasoning_notes": "Ghi chú lập luận nghiệp vụ hoặc kết quả phép tính đối chiếu",
      "confidence_score": 0.95,
      "citations": [
        {
          "chunk_id": "UUID chuẩn lấy từ search_documents (nếu trích từ tài liệu)",
          "quote_snippet": "Đoạn trích nguyên văn từ tài liệu nguồn"
        },
        {
          "record_id": "UUID chuẩn lấy từ query_cic hoặc query_t24 (nếu trích từ CIC/T24)",
          "quote_snippet": "Tóm tắt số liệu trích từ bản ghi truy vấn CIC/T24"
        }
      ]
    }
  ]
}
```"""

FORCE_FINAL_SYNTHESIS_PROMPT = """[CHỈ DẪN TỔNG HỢP KẾT QUẢ CUỐI CÙNG - ĐẠT GIỚI HẠN BƯỚC ĐIỀU TRA]
Phiên điều tra đã chạm ngưỡng giới hạn số bước hoặc thời gian cho phép.
Hãy DỪNG gọi thêm công cụ và tổng hợp ngay câu trả lời cuối cùng dựa trên toàn bộ bằng chứng và kết quả tính toán đã thu thập được cho đến thời điểm hiện tại:
1. Trình bày rõ các nội dung/chỉ tiêu ĐÃ kiểm tra và đối chiếu được kèm trích dẫn `[Tên tài liệu, Trang X]` hoặc `[Hệ thống CIC/T24]`.
2. Nêu rõ các nội dung/tài liệu CHƯA kịp kiểm tra hoặc còn thiếu thông tin (nếu có).
3. BẮT BUỘC trả về DUY NHẤT 1 JSON Object hợp lệ theo đúng cấu trúc `{"final_answer": "...", "insufficient_evidence": ..., "evidences": [...]}` đã quy định trong System Prompt, chỉ sử dụng các `chunk_id` có thật từ `search_documents` và `record_id` có thật từ `query_cic` / `query_t24` trước đó."""

JSON_REPAIR_PROMPT = """[CHỈ DẪN CHUẨN HÓA ĐỊNH DẠNG JSON]
Phản hồi vừa rồi của bạn chưa đúng định dạng JSON Object theo quy định.
Hãy chuyển đổi toàn bộ câu trả lời và bằng chứng vừa phân tích sang DUY NHẤT 1 JSON Object hợp lệ theo đúng schema:
{
  "final_answer": "Nội dung câu trả lời chi tiết bằng Markdown...",
  "insufficient_evidence": false,
  "evidences": [
    {
      "extracted_content": "...",
      "reasoning_notes": "...",
      "confidence_score": 0.9,
      "citations": [
        {
          "chunk_id": "UUID lấy từ search_documents (nếu từ tài liệu)",
          "quote_snippet": "Đoạn trích nguyên văn"
        },
        {
          "record_id": "UUID lấy từ query_cic / query_t24 (nếu từ CIC/T24)",
          "quote_snippet": "Tóm tắt kết quả truy vấn"
        }
      ]
    }
  ]
}
Chỉ trả về JSON Object, không kèm giải thích ngoài JSON."""

INTENT_GATE_SUFFIX_PROMPT = """[CHỈ DẪN PHÂN LOẠI Ý ĐỊNH - INTENT GATE]
Dựa trên lịch sử hội thoại và câu hỏi cuối cùng của người dùng ở trên, hãy phân loại ý định của câu hỏi vào ĐÚNG MỘT trong 3 nhãn sau:
- INVESTIGATE: Câu hỏi hoặc yêu cầu liên quan đến nghiệp vụ thẩm định tín dụng doanh nghiệp, phân tích tài chính, hồ sơ vay, CIC, T24, LOS, DMS, rủi ro tín dụng, quy định/chính sách tín dụng, hoặc câu hỏi nối tiếp (follow-up) cần phân tích chuyên môn.
- CHITCHAT: Câu chào hỏi xã giao, cảm ơn, làm quen hoặc hỏi cách sử dụng hệ thống trợ lý cơ bản không yêu cầu phân tích nghiệp vụ tín dụng.
- OUT_OF_SCOPE: Câu hỏi hoàn toàn nằm ngoài lĩnh vực tài chính - ngân hàng và thẩm định tín dụng doanh nghiệp (ví dụ: thời tiết, giải trí, nấu ăn, lập trình game, tư vấn y tế...).

Chỉ trả về DUY NHẤT tên nhãn (INVESTIGATE, CHITCHAT hoặc OUT_OF_SCOPE), không giải thích gì thêm."""


def _format_money(amount: Decimal | float | int | None, currency: str = "VND") -> str:
    """Định dạng số tiền có dấu phẩy phân tách hàng nghìn (ví dụ: `250,000,000,000 VND`)."""
    if amount is None:
        return "Chưa cập nhật"
    try:
        val = Decimal(str(amount))
        if val == val.to_integral_value():
            return f"{int(val):,} {currency}".strip()
        return f"{val:,.2f} {currency}".strip()
    except Exception:
        return f"{amount} {currency}".strip()


def format_workspace_context_header(
    workspace: Workspace | Any = None,
    application: CreditApplication | Any = None,
    company: Company | Any = None,
    *,
    workspace_id: uuid.UUID | str | None = None,
    application_id: uuid.UUID | str | None = None,
    company_name: str | None = None,
    company_type: str | None = None,
    tax_code: str | None = None,
    cif_code: str | None = None,
    legal_representative: str | None = None,
    industry: str | None = None,
    charter_capital: Decimal | float | int | None = None,
    requested_amount: Decimal | float | int | None = None,
    currency: str | None = None,
    loan_term_months: int | None = None,
    facility_type: str | None = None,
    loan_purpose: str | None = None,
    has_collateral: bool | None = None,
) -> str:
    """Sinh khối văn bản `[THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]` từ thực thể ORM hoặc tham số rời."""
    ws_id = workspace_id or (getattr(workspace, "workspace_id", None) if workspace is not None else None)
    app_id = (
        application_id
        or (getattr(application, "application_id", None) if application is not None else None)
        or (getattr(workspace, "credit_application_id", None) if workspace is not None else None)
    )
    c_name = company_name or (getattr(company, "company_name", None) if company is not None else None) or "Chưa xác định"
    c_type = company_type or (getattr(company, "company_type", None) if company is not None else None)
    c_tax = tax_code or (getattr(company, "tax_code", None) if company is not None else None) or "Chưa cập nhật"
    c_cif = cif_code or (getattr(company, "cif_code", None) if company is not None else None) or "Chưa cập nhật"
    c_rep = (
        legal_representative
        or (getattr(company, "legal_representative", None) if company is not None else None)
        or "Chưa cập nhật"
    )
    c_ind = industry or (getattr(company, "industry", None) if company is not None else None) or "Chưa cập nhật"
    c_cap = (
        charter_capital
        if charter_capital is not None
        else (getattr(company, "charter_capital", None) if company is not None else None)
    )

    req_amt = (
        requested_amount
        if requested_amount is not None
        else (getattr(application, "requested_amount", None) if application is not None else None)
    )
    curr = (
        currency
        or (getattr(application, "currency", None) if application is not None else None)
        or "VND"
    )
    term_months = (
        loan_term_months
        if loan_term_months is not None
        else (getattr(application, "loan_term_months", None) if application is not None else None)
    )
    fac_type = (
        facility_type
        or (getattr(application, "facility_type", None) if application is not None else None)
        or "Chưa cập nhật"
    )
    purpose = (
        loan_purpose
        or (getattr(application, "loan_purpose", None) if application is not None else None)
        or "Chưa cập nhật"
    )
    collateral_flag = (
        has_collateral
        if has_collateral is not None
        else (getattr(application, "has_collateral", None) if application is not None else None)
    )

    company_display = f"{c_name} (Loại hình: {c_type})" if c_type else str(c_name)
    term_display = f"{term_months} tháng" if term_months is not None else "Chưa cập nhật"
    collateral_display = "Có" if collateral_flag else "Không"

    lines = [
        "### [THÔNG TIN HỒ SƠ TÍN DỤNG HIỆN TẠI (HỆ THỐNG LOS)]",
        f"- Mã không gian thẩm định (workspace_id): {ws_id or 'Chưa cập nhật'}",
        f"- Mã hồ sơ LOS (application_id): {app_id or 'Chưa cập nhật'}",
        f"- Doanh nghiệp vay: {company_display}",
        f"- Mã số thuế (tax_code): {c_tax} | Mã CIF (cif_code): {c_cif}",
        f"- Người đại diện pháp luật: {c_rep} | Ngành nghề: {c_ind}",
        f"- Vốn điều lệ đăng ký trên LOS: {_format_money(c_cap, curr)}",
        f"- Khoản vay đề nghị: {_format_money(req_amt, curr)} | Kỳ hạn: {term_display} | Loại hình: {fac_type}",
        f"- Mục đích vay: {purpose} | Có tài sản bảo đảm: {collateral_display}",
    ]
    return "\n".join(lines)


def build_system_prompt_with_workspace(
    workspace_header: str | None = None,
    *,
    base_system_prompt: str = SYSTEM_PROMPT,
) -> str:
    """Ghép `workspace_header` vào cuối `SYSTEM_PROMPT` một cách an toàn và không trùng lặp."""
    header = (workspace_header or "").strip()
    if not header:
        return base_system_prompt
    if header in base_system_prompt:
        return base_system_prompt
    return f"{base_system_prompt}\n\n{header}"


def build_shared_prefix_messages(
    system_prompt: str,
    history_turns: Sequence[InteractionTurn],
    user_query: str,
) -> list[dict[str, Any]]:
    """Tạo danh sách `base_messages` dùng chung giữa Call 1 (Intent Gate) và Call 2 (Agent Loop Bước 0).

    Cấu trúc message:
      - Message 0 (`system`): `system_prompt` chuẩn.
      - Message `1..2k` (`user` / `assistant`): các lượt hỏi đáp đã hoàn tất (`COMPLETED`) và có `final_answer`.
      - Message cuối (`user`): câu hỏi hiện tại `user_query`.
    """
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
    ]

    for turn in history_turns:
        if turn.status == TurnStatus.COMPLETED and turn.final_answer:
            messages.append({"role": "user", "content": turn.user_query})
            messages.append({"role": "assistant", "content": turn.final_answer})

    messages.append({"role": "user", "content": user_query})
    return messages


def build_intent_gate_messages(
    base_messages: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Sao chép `base_messages` và nối thêm `INTENT_GATE_SUFFIX_PROMPT` cho Call 1 (Gatekeeper).

    Đảm bảo danh sách `base_messages` gốc không bị biến đổi (mutate) khi chuyển sang Call 2.
    """
    gate_messages = [dict(msg) for msg in base_messages]
    gate_messages.append({"role": "user", "content": INTENT_GATE_SUFFIX_PROMPT})
    return gate_messages
