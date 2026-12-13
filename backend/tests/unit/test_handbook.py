"""Cẩm nang nghiệp vụ: tách mục từ Markdown, mục lục, và công cụ `read_handbook`."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from app.modules.investigation.agent.safety import KNOWLEDGE_TAG, wrap_untrusted_tool_content
from app.modules.investigation.tools.handbook import (
    Handbook,
    build_handbook_index_block,
    parse_handbook_document,
)
from app.modules.investigation.tools.read_handbook import ReadHandbookTool

_MD = """---
doc_id: M04
authority_level: METHODOLOGY
---
# M04 — Playbook

## 2. Công thức xác định nhu cầu vốn (S7)
Giới thiệu.
### 2.1. Cho vay Hạn mức vốn lưu động (`HMTD VLĐ`)
- **Bước 1 — Thẩm định doanh thu kế hoạch:** so với doanh thu thực hiện.
- **Bước 5 — Hạn mức:** Nhu cầu VLĐ trừ vốn tự có trừ vay TCTD khác.
### 2.2. Cho vay theo món
Nội dung khác.
```
## 9. Không phải đề mục (trong khối code)
```
## 3. Nguồn trả nợ
Dòng tiền.
"""


def _doc():
    return parse_handbook_document(_MD, title="M04 - Playbook PAKD", doc_id=uuid.uuid4(), content_id=uuid.uuid4())


def test_sections_are_split_by_numbered_headings():
    doc = _doc()

    assert [s.ref for s in doc.sections] == ["M04 §2", "M04 §2.1", "M04 §2.2", "M04 §3"]
    parent = doc.sections[0].text
    assert "Bước 5" in parent and "Nội dung khác" in parent and "Dòng tiền" not in parent
    assert "Nội dung khác" not in doc.sections[1].text
    assert doc.sections[1].title == "Cho vay Hạn mức vốn lưu động (HMTD VLĐ)"


def test_statutory_law_is_not_a_handbook():
    md = _MD.replace("METHODOLOGY", "STATUTORY_LAW")
    assert parse_handbook_document(md, title="L01 - TT39", doc_id=uuid.uuid4(), content_id=uuid.uuid4()) is None


def test_index_block_lists_every_section():
    block = build_handbook_index_block(Handbook(documents=[_doc()]))

    assert "M04 §2.1 Cho vay Hạn mức vốn lưu động" in block
    assert build_handbook_index_block(Handbook()) is None


class _Chunk:
    def __init__(self, text: str, content_id: uuid.UUID):
        self.chunk_id = uuid.uuid4()
        self.content_id = content_id
        self.page_number = 1
        self.chunk_text = text


def _tool(doc, chunks):
    class _Scalars:
        def all(self):
            return chunks

    class _Session:
        async def scalars(self, _stmt):
            return _Scalars()

    @asynccontextmanager
    async def factory():
        yield _Session()

    async def loader():
        return Handbook(documents=[doc])

    return ReadHandbookTool(loader=loader, session_factory=factory)


async def test_read_handbook_returns_section_with_citable_chunks():
    doc = _doc()
    inside = _Chunk("- **Bước 5 — Hạn mức:** Nhu cầu VLĐ trừ vốn tự có trừ vay TCTD khác.", doc.content_id)
    outside = _Chunk("## 3. Nguồn trả nợ\nDòng tiền trả nợ theo kỳ và kịch bản bất lợi.", doc.content_id)

    res = await _tool(doc, [inside, outside]).run(section="m04 2.1")

    assert not res.is_error
    assert res.content["section"] == "M04 §2.1"
    assert [s["chunk_id"] for s in res.sources] == [str(inside.chunk_id)]
    assert res.content["citable_chunks"][0]["chunk_id"] == str(inside.chunk_id)


async def test_unknown_section_is_an_error():
    res = await _tool(_doc(), []).run(section="M04 §9.9")

    assert res.is_error and "M04" in res.content["error"]


def test_handbook_results_use_handbook_tag():
    assert wrap_untrusted_tool_content("read_handbook", {"text": "x"}).startswith(f"<{KNOWLEDGE_TAG}")


def test_verifier_ignores_handbook_section_refs():
    from app.modules.investigation.agent.verifier import _SECTION_REF_RE

    assert _SECTION_REF_RE.sub(" ", "Theo `P02 §1.3`, LTV tối đa 50%").count("1.3") == 0
    assert "50" in _SECTION_REF_RE.sub(" ", "Theo M04 §2.1 và § 5, tỷ lệ 50%")


async def test_at_most_four_handbook_reads_per_step():
    from app.modules.investigation.agent.loop import AgentLoop
    from app.modules.investigation.agent.state import AgentState
    from tests.fakes.llm import FakeLLMGateway

    doc = _doc()
    final = '{"final_answer": "Xong", "insufficient_evidence": false, "evidences": []}'
    script = [
        FakeLLMGateway.tool_calls([("read_handbook", {"section": "M04 §2.1"})] * 7),
        FakeLLMGateway.answer(final),
    ]
    state = AgentState.new(
        uuid.uuid4(), uuid.uuid4(), "q", max_steps=6, timeout_s=60, max_tool_calls=12,
        base_messages=[{"role": "user", "content": "q"}],
    )
    async for _ in AgentLoop(FakeLLMGateway(script), tools=[_tool(doc, [])]).run(state):
        pass

    assert state.lookup_calls == 4
    skipped = [m for m in state.messages if m.get("role") == "tool" and "tối đa 4 mục" in m["content"]]
    assert len(skipped) == 3
