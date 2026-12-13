"""JSON kết luận hỏng không được lọt ra màn hình chuyên viên."""

from __future__ import annotations

import uuid

from app.modules.investigation.agent.parser import parse_agent_final_output
from app.modules.investigation.agent.state import ExternalRecordMemoryItem


def _records() -> dict[str, ExternalRecordMemoryItem]:
    rid = uuid.uuid4()
    return {
        str(rid): ExternalRecordMemoryItem(
            record_id=rid,
            system_code="CIC",
            lookup_key="0300000000",
            summary_quote="CIC",
            response_status="SUCCESS",
        )
    }


def _answer_with_snippet(records: dict[str, ExternalRecordMemoryItem], snippet_line: str) -> str:
    rid = next(iter(records))
    return f"""{{
  "final_answer": "Điểm CIC là 785 [1].\\nXếp hạng AA.",
  "insufficient_evidence": false,
  "evidences": [
    {{
      "extracted_content": "Điểm tín dụng",
      "citations": [
        {{
          "record_id": "{rid}",
          {snippet_line}
        }}
      ]
    }}
  ]
}}"""


def test_unescaped_quotes_in_quote_snippet_are_repaired() -> None:
    records = _records()
    raw = _answer_with_snippet(records, '"quote_snippet": "credit_score": 785, "credit_rating": "AA"')

    parsed = parse_agent_final_output(raw, {}, external_records=records)

    assert parsed.is_valid_json
    assert parsed.final_answer == "Điểm CIC là 785 [1].\nXếp hạng AA."
    assert parsed.evidences[0].citations[0].quote_snippet == '"credit_score": 785, "credit_rating": "AA"'


def test_braces_in_valid_snippet_survive_repair_of_another() -> None:
    records = _records()
    rid = next(iter(records))
    latex = f'{{"record_id": "{rid}", "quote_snippet": "$\\\\frac{{a_{{KH}} - b}}{{b}}$"}}'
    broken = f'{{"record_id": "{rid}", "quote_snippet": "total": "12"}}'
    raw = (
        '{"final_answer": "A [1].", "evidences": [{"extracted_content": "x", "citations": [\n'
        f"{latex},\n{broken}]}}]}}"
    )

    parsed = parse_agent_final_output(raw, {}, external_records=records)

    assert parsed.is_valid_json
    assert parsed.evidences[0].citations[0].quote_snippet == "$\\frac{a_{KH} - b}{b}$"


def test_unrepairable_json_still_shows_only_the_answer() -> None:
    raw = '{"final_answer": "Doanh thu tăng [1].", "evidences": [{"extracted_content": }]}'

    parsed = parse_agent_final_output(raw)

    assert not parsed.is_valid_json
    assert parsed.final_answer == "Doanh thu tăng [1]."


def test_truncated_answer_is_unwrapped() -> None:
    parsed = parse_agent_final_output('{"final_answer": "Dòng 1\\nDòng 2 bị cắt')

    assert parsed.final_answer == "Dòng 1\nDòng 2 bị cắt"


def test_unescaped_quotes_inside_answer_are_kept() -> None:
    raw = '{"final_answer": "Mục đích "bổ sung vốn" hợp lệ.", "insufficient_evidence": false}'

    parsed = parse_agent_final_output(raw)

    assert parsed.final_answer == 'Mục đích "bổ sung vốn" hợp lệ.'


def test_plain_text_is_untouched() -> None:
    text = 'Trường "final_answer": "x" chỉ là ví dụ.'

    assert parse_agent_final_output(text).final_answer == text
