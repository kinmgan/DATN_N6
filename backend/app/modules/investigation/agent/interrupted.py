"""Tóm tắt phần đã tra được khi LLM đứt giữa chừng (không gọi LLM, không chép nội dung tài liệu)."""

from __future__ import annotations

from app.modules.investigation.agent.state import AgentState

LLM_INTERRUPTED_NOTICE = (
    "Mô hình AI tạm gián đoạn nên câu hỏi này chưa được phân tích xong. Vui lòng gửi lại câu hỏi."
)


def build_interrupted_summary(state: AgentState) -> str:
    """Thông báo gián đoạn kèm danh sách nguồn đã tra, lấy từ bộ nhớ phiên của agent."""
    sections: list[str] = [LLM_INTERRUPTED_NOTICE]

    doc_titles = dict.fromkeys(item.doc_title for item in state.working_memory.values())
    if doc_titles:
        sections.append(_section("Tài liệu đã tìm thấy", list(doc_titles)))

    external = dict.fromkeys(
        rec.system_code
        if rec.response_status == "SUCCESS"
        else f"{rec.system_code} (trạng thái: {rec.response_status})"
        for rec in state.external_records.values()
    )
    if external:
        sections.append(_section("Hệ thống ngoài đã tra cứu", list(external)))

    if state.calculations:
        sections.append(
            _section(
                "Phép tính đã thực hiện",
                [
                    f"{c.formula_name}: {c.result:,.2f}{f' {c.unit}' if c.unit else ''}"
                    for c in state.calculations
                ],
            )
        )

    return "\n\n".join(sections)


def _section(title: str, lines: list[str]) -> str:
    return f"**{title}:**\n" + "\n".join(f"- {line}" for line in lines)
