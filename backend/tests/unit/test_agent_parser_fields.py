"""Unit tests cho trường `fields` của đầu ra agent (sinh section thẩm định, Phase 3).

Kiểm tra: lọc mã/kỳ/dòng, trích dẫn bịa bị loại, giữ snippet gốc, cờ `fields_invalid`,
và hành vi chat không đổi khi không truyền `allowed_fields`.
"""

from __future__ import annotations

import json
import uuid

from app.modules.investigation.agent.parser import (
    build_numbered_sources,
    parse_agent_final_output,
)
from app.modules.investigation.agent.prompts import build_field_output_instruction
from app.modules.investigation.agent.state import (
    ChunkMemoryItem,
    ExternalRecordMemoryItem,
    FieldSpec,
)


def _chunk(quote: str = "Doanh thu thuần năm 2025 đạt 1.234,5 tỷ đồng.") -> ChunkMemoryItem:
    cid = uuid.uuid4()
    return ChunkMemoryItem(
        chunk_id=cid,
        content_id=uuid.uuid4(),
        doc_id=uuid.uuid4(),
        doc_title="BCTC 2025",
        document_type="BCTC",
        source_scope="workspace",
        page_number=3,
        quote=quote,
    )


def _memory(chunk: ChunkMemoryItem) -> dict[str, ChunkMemoryItem]:
    return {str(chunk.chunk_id): chunk}


REVENUE = FieldSpec(code="revenue", name="Doanh thu thuần", layout="PERIOD", data_type="NUMBER")
COMPANY_NAME = FieldSpec(code="company_name", name="Tên doanh nghiệp", layout="SINGLE", data_type="TEXT")
TOP_CUSTOMER = FieldSpec(code="top_customer", name="Khách hàng lớn", layout="LIST", data_type="TEXT")
SPECS = [REVENUE, COMPANY_NAME, TOP_CUSTOMER]


def _payload(fields: list[dict], **extra: object) -> str:
    body: dict[str, object] = {"final_answer": "Doanh thu năm 2025 đạt 1.234,5 tỷ đồng [1].", "evidences": []}
    body.update(extra)
    if fields is not None:
        body["fields"] = fields
    return json.dumps(body, ensure_ascii=False)


def _good_citation(chunk: ChunkMemoryItem, snippet: str = "1.234,5 tỷ đồng") -> dict:
    return {"chunk_id": str(chunk.chunk_id), "quote_snippet": snippet}


def test_chat_without_allowed_fields_ignores_fields_and_is_unchanged() -> None:
    chunk = _chunk()
    raw = _payload(
        [{"code": "revenue", "period": "2025", "value": "1234.5", "citations": [_good_citation(chunk)]}]
    )

    parsed = parse_agent_final_output(raw, _memory(chunk))

    assert parsed.is_valid_json is True
    assert parsed.fields == []
    assert parsed.fields_invalid is False


def test_valid_period_field_becomes_grounded_evidence() -> None:
    chunk = _chunk()
    raw = _payload(
        [{"code": "revenue", "period": "2025", "value": 1234.5, "citations": [_good_citation(chunk)]}]
    )

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert parsed.fields_invalid is False
    assert len(parsed.fields) == 1
    value = parsed.fields[0]
    assert value.code == "revenue"
    assert value.period == "2025"
    assert value.row is None
    assert value.raw_value == "1234.5"
    assert value.raw_snippets == ["1.234,5 tỷ đồng"]
    assert value.evidence is not None
    assert "Doanh thu thuần 2025: 1234.5" in value.evidence.extracted_content
    assert value.evidence.citations[0].chunk_id == chunk.chunk_id


def test_raw_snippet_is_kept_alongside_grounded_citation() -> None:
    chunk = _chunk("Dòng 1: không liên quan.\nDoanh thu thuần 2025: 1234.5 tỷ đồng.")
    raw = _payload(
        [{"code": "revenue", "period": "2025", "value": "1234.5", "citations": [_good_citation(chunk, "sai hoàn toàn")]}]
    )

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    value = parsed.fields[0]
    assert value.raw_snippets == ["sai hoàn toàn"]
    assert value.evidence is not None
    assert value.evidence.citations[0].chunk_id == chunk.chunk_id


def test_unknown_code_is_dropped_silently() -> None:
    chunk = _chunk()
    raw = _payload([{"code": "khong_co", "period": "2025", "value": "1", "citations": [_good_citation(chunk)]}])

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert parsed.fields == []
    assert parsed.fields_invalid is False


def test_bad_period_format_is_dropped_for_period_layout() -> None:
    chunk = _chunk()
    raw = _payload(
        [
            {"code": "revenue", "period": "2025-Q5", "value": "1", "citations": [_good_citation(chunk)]},
            {"code": "revenue", "period": None, "value": "2", "citations": [_good_citation(chunk)]},
            {"code": "revenue", "period": "2025-6T", "value": "3", "citations": [_good_citation(chunk)]},
        ]
    )

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert [(v.period, v.raw_value) for v in parsed.fields] == [("2025-6T", "3")]


def test_single_layout_clears_period_and_row() -> None:
    chunk = _chunk()
    raw = _payload(
        [{"code": "company_name", "period": "2025", "row": 4, "value": "CÔNG TY A", "citations": [_good_citation(chunk)]}]
    )

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    value = parsed.fields[0]
    assert value.period is None
    assert value.row is None


def test_list_layout_requires_row() -> None:
    chunk = _chunk()
    raw = _payload(
        [
            {"code": "top_customer", "value": "A", "citations": [_good_citation(chunk)]},
            {"code": "top_customer", "row": "1", "value": "B", "citations": [_good_citation(chunk)]},
            {"code": "top_customer", "row": -1, "value": "C", "citations": [_good_citation(chunk)]},
        ]
    )

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert [(v.row, v.raw_value) for v in parsed.fields] == [(1, "B")]


def test_fabricated_chunk_keeps_value_without_evidence() -> None:
    chunk = _chunk()
    fake = str(uuid.uuid4())
    raw = _payload([{"code": "revenue", "period": "2025", "value": "999", "citations": [{"chunk_id": fake, "quote_snippet": "x"}]}])

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert len(parsed.fields) == 1
    assert parsed.fields[0].raw_value == "999"
    assert parsed.fields[0].evidence is None


def test_only_grounded_field_evidence_is_kept() -> None:
    chunk = _chunk()
    raw = _payload([
        {"code": "revenue", "period": "2025", "value": "1", "citations": [_good_citation(chunk)]},
        {"code": "revenue", "period": "2024", "value": "2", "citations": [{"chunk_id": str(uuid.uuid4()), "quote_snippet": "x"}]},
    ])

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)
    field_evidences = [v.evidence for v in parsed.fields if v.evidence is not None]

    assert len(field_evidences) == 1
    assert len(build_numbered_sources(field_evidences)) == 1


def test_duplicate_key_keeps_first_only() -> None:
    chunk = _chunk()
    raw = _payload([
        {"code": "revenue", "period": "2025", "value": "1", "citations": [_good_citation(chunk)]},
        {"code": "revenue", "period": "2025", "value": "2", "citations": [_good_citation(chunk)]},
    ])

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert [v.raw_value for v in parsed.fields] == ["1"]


def test_one_malformed_item_does_not_drop_others() -> None:
    chunk = _chunk()
    raw = _payload([
        "không phải object",
        {"code": "revenue", "period": "2025", "value": "1", "citations": [_good_citation(chunk)]},
    ])

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert parsed.is_valid_json is True
    assert parsed.fields_invalid is False
    assert [v.raw_value for v in parsed.fields] == ["1"]


def test_missing_fields_key_marks_fields_invalid() -> None:
    chunk = _chunk()
    raw = json.dumps({"final_answer": "Trả lời [1].", "evidences": []}, ensure_ascii=False)

    parsed = parse_agent_final_output(raw, _memory(chunk), allowed_fields=SPECS)

    assert parsed.is_valid_json is True
    assert parsed.fields == []
    assert parsed.fields_invalid is True


def test_broken_json_marks_fields_invalid_when_fields_requested() -> None:
    chunk = _chunk()

    parsed = parse_agent_final_output("không phải json chút nào", _memory(chunk), allowed_fields=SPECS)

    assert parsed.is_valid_json is False
    assert parsed.fields == []
    assert parsed.fields_invalid is True


def test_broken_json_without_allowed_fields_keeps_chat_behavior() -> None:
    chunk = _chunk()

    parsed = parse_agent_final_output("không phải json chút nào", _memory(chunk))

    assert parsed.fields_invalid is False


def test_external_record_citation_is_grounded_for_fields() -> None:
    record_id = uuid.uuid4()
    record = ExternalRecordMemoryItem(
        record_id=record_id,
        system_code="CIC",
        lookup_key="0101",
        summary_quote="Tổng dư nợ: 500 triệu",
    )
    raw = _payload([
        {"code": "revenue", "period": "2025", "value": "500", "citations": [{"record_id": str(record_id), "quote_snippet": "Tổng dư nợ: 500 triệu"}]},
    ])

    parsed = parse_agent_final_output(
        raw, {}, external_records={str(record_id): record}, allowed_fields=SPECS
    )

    assert parsed.fields[0].evidence is not None
    assert parsed.fields[0].evidence.citations[0].external_query_record_id == record_id


def test_build_field_output_instruction_lists_codes_and_layouts() -> None:
    text = build_field_output_instruction(SPECS)

    assert "code=`revenue`" in text
    assert "code=`top_customer`" in text
    assert "`row` bắt buộc" in text
    assert "`period` bắt buộc" in text
    assert "`fields`" in text
