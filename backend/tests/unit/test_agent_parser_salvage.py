"""JSON kết luận hỏng một chỗ không được làm mất bằng chứng có thật (eval C42)."""

from __future__ import annotations

import uuid

from app.modules.investigation.agent.loop import _is_ungrounded
from app.modules.investigation.agent.parser import parse_agent_final_output
from app.modules.investigation.agent.state import AgentState
from tests.unit.test_agent_loop_phase1 import _make_memory_chunk

HN = _make_memory_chunk(quote="320 | 8. Vay ngắn hạn | 22 917.580.568.886 762.873.933.477", doc_title="BCTC hợp nhất 2025")
RIENG = _make_memory_chunk(quote="Vay ngân hàng 872.155.372.117 1.104.616.601.783", doc_title="BCTC riêng 6T/2026")
DHCD = _make_memory_chunk(
    quote="- Dư nợ vay ngắn hạn ngân hàng tại ngày 31/12/2025: 872.155.372.117 đồng", doc_title="Tài liệu ĐHĐCĐ 2026"
)
MEMORY = {str(c.chunk_id): c for c in (HN, RIENG, DHCD)}

# Cùng kiểu lỗi model đã viết ở C42: khóa `quote_snippet` thiếu `":` ở bằng chứng thứ 3
BROKEN = f"""```json
{{
  "final_answer": "Vay ngắn hạn hợp nhất **917.580.568.886** [1], riêng lẻ **872.155.372.117** [2, 3]; chênh lệch 45.425.196.769 VND [4].",
  "insufficient_evidence": false,
  "evidences": [
    {{
      "extracted_content": "Vay ngắn hạn hợp nhất 917.580.568.886 VND.",
      "citations": [{{"chunk_id": "{HN.chunk_id}", "quote_snippet": "320 | 8. Vay ngắn hạn | 22 917.580.568.886"}}]
    }},
    {{
      "extracted_content": "Vay ngân hàng riêng lẻ đầu kỳ 872.155.372.117 VND.",
      "citations": [{{"chunk_id": "{RIENG.chunk_id}", "quote_snippet": "Vay ngân hàng 872.155.372.117"}}]
    }},
    {{
      "extracted_content": "ĐHĐCĐ xác nhận 872.155.372.117 VND.",
      "citations": [
        {{
          "chunk_id": "{DHCD.chunk_id}",
          "quote_snippet "- Dư nợ vay ngắn hạn ngân hàng tại ngày 31/12/2025: 872.155.372.117 đồng"
        }}
      ]
    }},
    {{
      "extracted_content": "Chênh lệch 45.425.196.769 VND.",
      "citations": []
    }}
  ]
}}
```"""


def test_broken_json_keeps_real_evidences() -> None:
    parsed = parse_agent_final_output(BROKEN, MEMORY)

    assert not parsed.is_valid_json
    assert parsed.final_answer.startswith("Vay ngắn hạn hợp nhất")
    assert "[2] [3]" in parsed.final_answer
    assert "[2, 3]" not in parsed.final_answer
    cited = [c.chunk_id for ev in parsed.evidences for c in ev.citations]
    assert cited == [HN.chunk_id, RIENG.chunk_id, DHCD.chunk_id]
    # Trích đoạn hỏng được lấy lại từ bộ nhớ phiên
    assert parsed.evidences[2].citations[0].quote_snippet == DHCD.quote

    state = AgentState.new(uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60.0, max_tool_calls=7)
    assert not _is_ungrounded(state, parsed)


def test_broken_json_with_unknown_chunk_ids_stays_ungrounded() -> None:
    fake = BROKEN
    for c in (HN, RIENG, DHCD):
        fake = fake.replace(str(c.chunk_id), str(uuid.uuid4()))

    parsed = parse_agent_final_output(fake, MEMORY)

    assert parsed.evidences == []
    state = AgentState.new(uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60.0, max_tool_calls=7)
    assert _is_ungrounded(state, parsed)
