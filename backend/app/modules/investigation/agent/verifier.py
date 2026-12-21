"""Bước VERIFYING (nhẹ, chỉ quan sát): kiểm chứng trích dẫn trong câu trả lời cuối.

Với mỗi câu có ký hiệu trích dẫn `[n]`: số trong câu phải có trong CHÍNH nguồn `[n]` (chunk tài liệu)
hoặc kết quả `calculate` của phiên. Câu không có `[n]` chỉ bị báo khi số trong câu không xuất hiện ở bất kỳ
dữ liệu nào của phiên (`known_numbers`): đó là số model tự tính nhẩm hoặc tự đặt.
Việc kiểm tra/sửa `quote_snippet` thuộc về parser (`repair_quote_snippet`), không lặp lại ở đây.

Không gọi LLM. Vòng lặp dùng `unsupported_numbers` để cho model một lượt sửa, còn sót thì gắn cảnh báo vào câu
(`annotate_unsupported_numbers`). `wrong_source_numbers` (số có trong nguồn khác) chỉ ghi nhận.
Nguồn CIC/T24 chỉ có `summary_quote` ngắn nên không kiểm số theo nguồn đó (đếm là `unverifiable_sources`).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from app.modules.investigation.agent.parser import build_numbered_sources
from app.modules.investigation.agent.quote_utils import (
    extract_numbers,
    extract_numbers_with_tolerance,
    is_trivial_number,
    number_in,
)
from app.modules.investigation.agent.state import (
    ChunkMemoryItem,
    ParsedEvidence,
)

_CITATION_NUM_RE = re.compile(r"\[(\d+)\]")
# Mã mục cẩm nang ("P02 §1.3", "M04 2.1") không phải số liệu
_SECTION_REF_RE = re.compile(r"\b[A-Z]\d{2}\s*§?\s*\d+(?:\.\d+)*|§\s*\d+(?:\.\d+)*")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass(slots=True)
class VerificationReport:
    """Kết quả kiểm chứng nhẹ của một câu trả lời."""

    cited_sentences: int = 0
    checked_numbers: int = 0
    unsupported_numbers: list[dict[str, Any]] = field(default_factory=list)
    wrong_source_numbers: list[dict[str, Any]] = field(default_factory=list)
    unverifiable_sources: int = 0

    @property
    def has_issues(self) -> bool:
        return bool(self.unsupported_numbers or self.wrong_source_numbers)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["has_issues"] = self.has_issues
        return data


def verify_final_answer(
    final_answer: str,
    evidences: list[ParsedEvidence],
    working_memory: dict[str, ChunkMemoryItem],
    calculations: list[Any],
    external_numbers: list[float] | None = None,
    known_numbers: list[float] | None = None,
) -> VerificationReport:
    """Kiểm chứng từng cặp (câu, `[n]`) và quote_snippet; không bao giờ ném lỗi ra ngoài."""
    report = VerificationReport()
    if not final_answer or not evidences:
        return report

    chunk_by_id = {str(k).lower(): v for k, v in working_memory.items()}
    num_to_source = build_numbered_sources(evidences)

    chunk_numbers: dict[str, list[float]] = {
        cid: extract_numbers(item.quote) for cid, item in chunk_by_id.items()
    }
    calc_numbers: list[float] = []
    for calc in calculations:
        calc_numbers.append(float(calc.result))
        calc_numbers.extend(float(v) for v in calc.variables.values())

    for ev in evidences:
        for cit in ev.citations:
            if cit.chunk_id is None:
                report.unverifiable_sources += 1

    # Số trong câu có [n] phải có trong nguồn [n] (hoặc kết quả calculate)
    for sentence in (s.strip() for s in _SENTENCE_SPLIT_RE.split(final_answer)):
        if not sentence:
            continue
        cited_nums = {int(n) for n in _CITATION_NUM_RE.findall(sentence)}
        if not cited_nums:
            if known_numbers is not None:
                for value, tol in extract_numbers_with_tolerance(_SECTION_REF_RE.sub(" ", sentence)):
                    if is_trivial_number(value) or number_in(value, calc_numbers, abs_tol=tol):
                        continue
                    if not number_in(value, known_numbers, abs_tol=tol):
                        report.unsupported_numbers.append({"number": value, "sentence": sentence[:200]})
            continue
        report.cited_sentences += 1

        sources = [num_to_source[n] for n in cited_nums if n in num_to_source]
        doc_sources = [uid for kind, uid in sources if kind == "D"]
        if not doc_sources:
            continue  # chỉ cite CIC/T24 hoặc số [n] không tồn tại -> không kiểm số theo nguồn

        own_numbers = [n for uid in doc_sources for n in chunk_numbers.get(uid, [])]
        other_numbers = [
            n for uid, nums in chunk_numbers.items() if uid not in doc_sources for n in nums
        ]
        # Số có trong kết quả CIC/T24 của phiên: có nguồn nhưng trích sai chỗ, không phải số bịa
        other_numbers.extend(external_numbers or [])
        for value, tol in extract_numbers_with_tolerance(_SECTION_REF_RE.sub(" ", sentence)):
            if is_trivial_number(value):
                continue
            report.checked_numbers += 1
            if number_in(value, own_numbers, abs_tol=tol) or number_in(value, calc_numbers, abs_tol=tol):
                continue
            record = {"number": value, "sentence": sentence[:200]}
            if number_in(value, other_numbers, abs_tol=tol):
                report.wrong_source_numbers.append(record)
            else:
                report.unsupported_numbers.append(record)

    return report


UNVERIFIED_MARK = "⚠️"


def format_vn_number(value: float) -> str:
    """Số theo kiểu Việt Nam: nghìn bằng dấu chấm, thập phân bằng dấu phẩy (bỏ số 0 thừa)."""
    if value == int(value):
        return f"{int(value):,}".replace(",", ".")
    text = f"{value:,.4f}".rstrip("0").rstrip(".")
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def annotate_unsupported_numbers(final_answer: str, unsupported: list[dict[str, Any]]) -> str:
    """Gắn cảnh báo vào cuối dòng chứa số không đối chiếu được với nguồn (trong ô cuối nếu là dòng bảng)."""
    if not final_answer or not unsupported:
        return final_answer
    lines = final_answer.split("\n")
    marks: dict[int, list[str]] = {}
    for item in unsupported:
        sentence = str(item.get("sentence") or "").strip()
        if not sentence:
            continue
        for idx, line in enumerate(lines):
            if sentence in line or line.strip() and line.strip() in sentence:
                label = format_vn_number(float(item["number"]))
                if label not in marks.setdefault(idx, []):
                    marks[idx].append(label)
                break
    for idx, labels in marks.items():
        note = f" {UNVERIFIED_MARK} *chưa đối chiếu được với nguồn: {'; '.join(labels)}*"
        line = lines[idx].rstrip()
        if line.startswith("|") and line.endswith("|") and len(line) > 1:
            lines[idx] = line[:-1].rstrip() + note + " |"
        else:
            lines[idx] = line + note
    return "\n".join(lines)
