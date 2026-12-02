"""Chuyển bản phiên âm vision (text + bảng markdown) thành `OcrBlock` mà chunker của backend hiểu.

Bảng markdown -> `OcrBlock(block_type="table", table=TableData)` để chunker cắt bảng THEO HÀNG và lặp lại header
(giống bảng do OCR pipeline sinh ra). Không có bbox (CHK-02 n/a).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.infrastructure.document_processing.ocr import OcrBlock  # noqa: E402
from app.infrastructure.document_processing.table_parser import TableCell, TableData  # noqa: E402


def _is_sep(line: str) -> bool:
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return bool(cells) and all(c and set(c) <= set("-: ") for c in cells)


def _table_from_lines(lines: list[str]) -> TableData:
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines if not _is_sep(ln)]
    n_cols = max(len(r) for r in rows)
    cells = [TableCell(row=i, col=j, text=t) for i, r in enumerate(rows) for j, t in enumerate(r) if t]
    return TableData(n_rows=len(rows), n_cols=n_cols, box=(0.0, 0.0, 1.0, 1.0), cells=cells, source="ocr")


def markdown_to_blocks(text: str, page: int, start_index: int) -> list[OcrBlock]:
    """Tách một khối phiên âm thành các khối text / bảng liên tiếp."""
    out: list[OcrBlock] = []
    buf: list[str] = []
    tbl: list[str] = []
    idx = start_index

    def flush_text() -> None:
        nonlocal idx
        if buf and "".join(buf).strip():
            out.append(OcrBlock(page_number=page, paragraph_index=idx, text="\n".join(buf), source="ocr"))
            idx += 1
        buf.clear()

    def flush_table() -> None:
        nonlocal idx
        if len(tbl) >= 2:
            t = _table_from_lines(tbl)
            out.append(
                OcrBlock(page_number=page, paragraph_index=idx, text=t.to_markdown(), block_type="table", source="ocr", table=t)
            )
            idx += 1
        else:
            buf.extend(tbl)
        tbl.clear()

    for ln in text.split("\n"):
        if ln.lstrip().startswith("|"):
            flush_text()
            tbl.append(ln)
        else:
            flush_table()
            buf.append(ln)
    flush_table()
    flush_text()
    return out


def transcript_to_blocks(pages: list[dict]) -> tuple[list[OcrBlock], list[int]]:
    blocks: list[OcrBlock] = []
    page_numbers: list[int] = []
    for p in pages:
        pno = int(p["page"])
        page_numbers.append(pno)
        idx = 0
        for text in p["blocks"]:
            new = markdown_to_blocks(text, pno, idx)
            blocks.extend(new)
            idx += len(new)
    return blocks, page_numbers
