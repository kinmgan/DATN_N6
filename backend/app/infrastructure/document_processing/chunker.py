"""Chia văn bản thành chunk, giữ nguồn gốc (trang, đoạn, bounding box) để trích dẫn NFR-004."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.infrastructure.document_processing.ocr import OcrBlock


@dataclass(slots=True)
class Chunk:
    text: str
    page_number: int | None
    paragraph_index: int | None
    bounding_boxes: list[dict[str, Any]] | None


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    parts, start = [], 0
    step = max(1, max_chars - overlap)
    while start < len(text):
        parts.append(text[start : start + max_chars])
        start += step
    return parts


def chunk_blocks(blocks: list[OcrBlock], *, max_chars: int = 1200, overlap_chars: int = 150) -> list[Chunk]:
    """Gom các khối liên tiếp CÙNG TRANG tới `max_chars`; khối quá dài được cắt có chồng lấn."""
    chunks: list[Chunk] = []
    buf: list[OcrBlock] = []
    size = 0

    def flush() -> None:
        nonlocal buf, size
        if not buf:
            return
        chunks.append(
            Chunk(
                text="\n".join(b.text for b in buf),
                page_number=buf[0].page_number,
                paragraph_index=buf[0].paragraph_index,
                bounding_boxes=[{"page": b.page_number, **b.bbox} for b in buf if b.bbox] or None,
            )
        )
        buf, size = [], 0

    for b in blocks:
        if len(b.text) > max_chars:
            flush()
            for piece in _split_long(b.text, max_chars, overlap_chars):
                chunks.append(
                    Chunk(
                        piece,
                        b.page_number,
                        b.paragraph_index,
                        [{"page": b.page_number, **b.bbox}] if b.bbox else None,
                    )
                )
            continue
        if buf and (buf[0].page_number != b.page_number or size + len(b.text) > max_chars):
            flush()
        buf.append(b)
        size += len(b.text) + 1
    flush()
    return chunks
