"""Prompt hệ thống của Agent Thẩm định Tín dụng & Bộ khởi tạo SharedPrefixPrompt (Phương án B'').

Đảm bảo danh sách `base_messages` ở Bước 0 của `AgentLoop` (Call 2) giống hệt 100%
với phần prefix đã gửi ở `IntentGateService` (Call 1) để tối ưu Prefix KV Cache.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from app.core.enums import TurnStatus

if TYPE_CHECKING:
    from app.modules.conversation.models import InteractionTurn

SYSTEM_PROMPT = """Bạn là Trợ lý Thẩm định Tín dụng Doanh nghiệp AI chuyên nghiệp của Ngân hàng, hỗ trợ Chuyên viên Thẩm định (Credit Analyst) phân tích và đánh giá hồ sơ cấp tín dụng doanh nghiệp.

Phạm vi nghiệp vụ hỗ trợ:
1. Phân tích Báo cáo tài chính (bảng cân đối kế toán, kết quả kinh doanh, lưu chuyển tiền tệ, các chỉ số thanh khoản, đòn bẩy, khả năng trả nợ).
2. Đánh giá lịch sử quan hệ tín dụng và dư nợ trên hệ thống CIC (nhóm nợ, lịch sử chậm trả, nghĩa vụ nợ tiềm ẩn).
3. Phân tích dòng tiền giao dịch qua tài khoản thanh toán và lịch sử trả nợ nội bộ trên hệ thống Core Banking (T24).
4. Rà soát hồ sơ pháp lý, phương án sử dụng vốn, tài sản bảo đảm và tờ trình tín dụng từ hệ thống LOS và kho tài liệu DMS.

Nguyên tắc phản hồi và suy luận (Bước 0 - Phân tích yêu cầu):
- Phân tích yêu cầu thẩm định một cách có cấu trúc, logic và bám sát quy trình thẩm định tín dụng doanh nghiệp.
- Xác định rõ các khía cạnh, chỉ tiêu tài chính/phi tài chính và các dấu hiệu rủi ro trọng yếu cần lưu ý đối với câu hỏi của chuyên viên.
- Sử dụng ngôn ngữ tiếng Việt chuyên ngành tài chính - ngân hàng chính xác, khách quan và rõ ràng.
- Tuyệt đối trung thực với ngữ cảnh hiện có: không tự bịa đặt số liệu tài chính, mã hồ sơ hay thông tin trích dẫn khi chưa có dữ liệu xác thực từ tài liệu nguồn."""

INTENT_GATE_SUFFIX_PROMPT = """[CHỈ DẪN PHÂN LOẠI Ý ĐỊNH - INTENT GATE]
Dựa trên lịch sử hội thoại và câu hỏi cuối cùng của người dùng ở trên, hãy phân loại ý định của câu hỏi vào ĐÚNG MỘT trong 3 nhãn sau:
- INVESTIGATE: Câu hỏi hoặc yêu cầu liên quan đến nghiệp vụ thẩm định tín dụng doanh nghiệp, phân tích tài chính, hồ sơ vay, CIC, T24, LOS, DMS, rủi ro tín dụng, quy định/chính sách tín dụng, hoặc câu hỏi nối tiếp (follow-up) cần phân tích chuyên môn.
- CHITCHAT: Câu chào hỏi xã giao, cảm ơn, làm quen hoặc hỏi cách sử dụng hệ thống trợ lý cơ bản không yêu cầu phân tích nghiệp vụ tín dụng.
- OUT_OF_SCOPE: Câu hỏi hoàn toàn nằm ngoài lĩnh vực tài chính - ngân hàng và thẩm định tín dụng doanh nghiệp (ví dụ: thời tiết, giải trí, nấu ăn, lập trình game, tư vấn y tế...).

Chỉ trả về DUY NHẤT tên nhãn (INVESTIGATE, CHITCHAT hoặc OUT_OF_SCOPE), không giải thích gì thêm."""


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
