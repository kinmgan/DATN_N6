"""Đối soát trích dẫn tất định (không gọi LLM): bổ sung nguồn bị LLM bỏ sót khỏi `evidences`.

Lỗi thực tế: LLM viết ngưỡng của quy định (P01/P02...) vào câu trả lời nhưng chỉ khai `chunk_id` của tài liệu
hồ sơ trong `evidences`, nên ký hiệu `[n]` trỏ sai nguồn. Ở đây, với mỗi câu có `[n]` chứa một số KHÔNG có trong
nguồn đã trích nhưng có trong đúng một chunk khác của `working_memory` và chunk đó giống câu về ngữ nghĩa,
ta thêm chunk đó làm nguồn bổ sung (đánh số tiếp theo, không làm lệch `[n]` đã có) và chèn `[k]` vào câu.

Thiết kế bảo thủ: thà bỏ sót còn hơn gắn nhầm nguồn (xem `_MIN_SHARED_TOKENS`, `_MIN_COVERAGE`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.modules.investigation.agent.quote_utils import (
    extract_numbers,
    is_trivial_number,
    line_containing_number,
    normalize_text,
    number_in,
)
from app.modules.investigation.agent.state import (
    ChunkMemoryItem,
    ParsedCitation,
    ParsedEvidence,
)

_CITATION_NUM_RE = re.compile(r"\[(\d+)\]")
_SENTENCE_SPLIT_RE = re.compile(r"((?<=[.!?])\s+|\n+)")
_TOKEN_RE = re.compile(r"[^\W\d_]{3,}", flags=re.UNICODE)

# Chunk bổ sung phải trùng đủ nhiều từ với câu: tránh gắn nhầm khi con số chỉ trùng ngẫu nhiên (vd 80%).
_MIN_SHARED_TOKENS = 6
_MIN_COVERAGE = 0.5


@dataclass(slots=True)
class ReconcileReport:
    added_sources: int = 0
    patched_sentences: list[str] = field(default_factory=list)


def _tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(normalize_text(_CITATION_NUM_RE.sub(" ", text))))


def _best_extra_chunk(
    sentence: str,
    value: float,
    candidates: dict[str, ChunkMemoryItem],
    chunk_numbers: dict[str, list[float]],
    exclude: set[str],
) -> ChunkMemoryItem | None:
    sentence_tokens = _tokens(sentence)
    if not sentence_tokens:
        return None
    best: tuple[int, ChunkMemoryItem] | None = None
    for cid, item in candidates.items():
        if cid in exclude or not number_in(value, chunk_numbers.get(cid, []), rel_tol=1e-9):
            continue
        shared = len(sentence_tokens & _tokens(item.quote))
        if shared < _MIN_SHARED_TOKENS or shared / len(sentence_tokens) < _MIN_COVERAGE:
            continue
        if best is None or shared > best[0]:
            best = (shared, item)
    return best[1] if best else None


def reconcile_citations(
    final_answer: str,
    evidences: list[ParsedEvidence],
    working_memory: dict[str, ChunkMemoryItem],
) -> tuple[str, list[ParsedEvidence], ReconcileReport]:
    """Trả `(final_answer, evidences)` đã bổ sung nguồn thiếu. Không bao giờ ném lỗi, không đổi `[n]` có sẵn."""
    # Import cục bộ để tránh vòng phụ thuộc (parser.py gọi hàm này)
    from app.modules.investigation.agent.parser import build_numbered_sources

    report = ReconcileReport()
    if not final_answer or not evidences or not working_memory:
        return final_answer, evidences, report

    chunks = {str(k).lower(): v for k, v in working_memory.items()}
    chunk_numbers = {cid: extract_numbers(item.quote) for cid, item in chunks.items()}
    out_evidences = list(evidences)
    parts = _SENTENCE_SPLIT_RE.split(final_answer)

    for i in range(0, len(parts), 2):  # phần tử chẵn là câu, lẻ là dấu ngăn cách
        sentence = parts[i]
        cited = {int(n) for n in _CITATION_NUM_RE.findall(sentence)}
        if not cited:
            continue
        numbered = build_numbered_sources(out_evidences)
        doc_sources = {numbered[n][1] for n in cited if n in numbered and numbered[n][0] == "D"}
        if not doc_sources:
            continue
        own_numbers = [n for uid in doc_sources for n in chunk_numbers.get(uid, [])]

        for value in extract_numbers(sentence):
            if is_trivial_number(value) or number_in(value, own_numbers):
                continue
            extra = _best_extra_chunk(sentence, value, chunks, chunk_numbers, doc_sources)
            if extra is None:
                continue
            line = line_containing_number(extra.quote, value)
            if line is None:
                continue
            extra_id = str(extra.chunk_id).lower()
            numbered = build_numbered_sources(out_evidences)
            number = next((n for n, (k, uid) in numbered.items() if k == "D" and uid == extra_id), None)
            if number is None:
                out_evidences.append(
                    ParsedEvidence(
                        extracted_content=f"Đối chiếu nguồn bổ sung: {line[:300]}",
                        reasoning_notes="Tự động bổ sung nguồn vì số liệu trong câu có ở đoạn này, không có ở nguồn đã trích.",
                        confidence_score=0.6,
                        citations=[ParsedCitation(chunk_id=extra.chunk_id, quote_snippet=line)],
                    )
                )
                report.added_sources += 1
                number = max(build_numbered_sources(out_evidences))
            markers = list(_CITATION_NUM_RE.finditer(sentence))
            tail = markers[-1].end()
            if f"[{number}]" not in sentence:
                sentence = f"{sentence[:tail]} [{number}]{sentence[tail:]}"
                parts[i] = sentence
                report.patched_sentences.append(sentence[:200])
            doc_sources.add(extra_id)
            own_numbers.extend(chunk_numbers.get(extra_id, []))

    if not report.patched_sentences:
        return final_answer, evidences, report
    return "".join(parts), out_evidences, report
