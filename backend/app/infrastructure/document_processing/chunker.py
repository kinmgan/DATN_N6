"""Chia văn bản thành chunk, giữ nguồn gốc (trang, đoạn, bounding box) để trích dẫn NFR-004.

Bảng (`block_type == "table"`) luôn là chunk riêng; bảng dài được cắt theo HÀNG và lặp lại header
để mỗi chunk vẫn tự đọc hiểu được khi truy hồi.
"""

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
    block_type: str = "text"


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    step = max(1, max_chars - max(0, overlap))
    # Văn bản không có khoảng trắng: cắt trượt cố định theo step
    if " " not in text and "\n" not in text:
        parts: list[str] = []
        start = 0
        while start < len(text):
            parts.append(text[start : start + max_chars])
            start += step
        return parts

    parts = []
    start = 0
    n = len(text)
    while start < n:
        while start < n and text[start].isspace():
            start += 1
        if start >= n:
            break
        if n - start <= max_chars:
            parts.append(text[start:].strip())
            break
        end = start + max_chars
        # Ưu tiên cắt ở khoảng trắng gần nhất để không làm đứt từ tiếng Việt
        ws = max(text.rfind(" ", start, end + 1), text.rfind("\n", start, end + 1))
        if ws > start:
            end = ws
        piece = text[start:end].strip()
        if piece:
            parts.append(piece)
        if end >= n:
            break
        # Lùi lại khoảng overlap nhưng căn vào đầu từ tiếp theo
        target_next = max(start + 1, end - max(0, overlap))
        if target_next < end:
            next_ws = text.find(" ", target_next, end)
            start = (next_ws + 1) if next_ws != -1 else end
        else:
            start = max(start + step, end)
    return parts


def _box_of(b: OcrBlock) -> list[dict[str, Any]] | None:
    if not b.bbox:
        return None
    box: dict[str, Any] = {"page": b.page_number, **b.bbox}
    if b.block_type != "text":
        box["type"] = b.block_type
    return [box]


def _chunk_table(b: OcrBlock, max_chars: int, overlap_chars: int) -> list[Chunk]:
    boxes = _box_of(b)
    if len(b.text) <= max_chars or b.table is None or b.table.n_rows <= 2:
        pieces = _split_long(b.text, max_chars, overlap_chars)
        return [Chunk(p, b.page_number, b.paragraph_index, boxes, "table") for p in pieces]

    header_len = len(b.table.to_markdown(rows=[]))
    chunks: list[Chunk] = []
    group: list[int] = []
    size = header_len
    for r in range(1, b.table.n_rows):
        row_len = len(b.table.to_markdown(rows=[r])) - header_len
        if group and size + row_len > max_chars:
            chunks.append(Chunk(b.table.to_markdown(rows=group), b.page_number, b.paragraph_index, boxes, "table"))
            group, size = [], header_len
        group.append(r)
        size += row_len
    if group:
        chunks.append(Chunk(b.table.to_markdown(rows=group), b.page_number, b.paragraph_index, boxes, "table"))
    return chunks


def chunk_blocks(blocks: list[OcrBlock], *, max_chars: int = 1200, overlap_chars: int = 150) -> list[Chunk]:
    """Gom các khối văn bản liên tiếp CÙNG TRANG tới `max_chars`; khối quá dài được cắt có chồng lấn."""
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
        if b.block_type == "table":
            flush()
            chunks.extend(_chunk_table(b, max_chars, overlap_chars))
            continue
        if len(b.text) > max_chars:
            flush()
            for piece in _split_long(b.text, max_chars, overlap_chars):
                chunks.append(Chunk(piece, b.page_number, b.paragraph_index, _box_of(b)))
            continue
        if buf and (buf[0].page_number != b.page_number or size + len(b.text) > max_chars):
            flush()
        buf.append(b)
        size += len(b.text) + 1
    flush()
    return chunks
