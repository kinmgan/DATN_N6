"""Helper đọc cấu trúc bảng (báo cáo tài chính, phụ lục văn bản pháp lý...).

Hai nguồn:
- PDF có text layer: dùng bộ dò bảng của PyMuPDF (`page.find_tables()`, dựa trên đường kẻ + căn chữ).
- Kết quả OCR (ảnh / PDF scan): heuristic dựng lưới từ các dòng chữ - gom HÀNG theo trục y, gom CỘT
  bằng cách hợp các khoảng [x0, x1] chồng lấn; một vùng là bảng khi có >= `min_rows` hàng liên tiếp,
  mỗi hàng >= `min_cols` ô và các ô rơi vào cùng hệ cột.

Bảng được biểu diễn thống nhất bằng `TableData` (ô có tọa độ) và xuất Markdown để chunk/embed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import median
from typing import Any

from app.infrastructure.document_processing.layout import (
    Box,
    TextLine,
    group_rows,
    make_bbox,
    union_box,
)


@dataclass(slots=True)
class TableCell:
    row: int
    col: int
    text: str
    box: Box | None = None
    row_span: int = 1
    col_span: int = 1


@dataclass(slots=True)
class TableData:
    n_rows: int
    n_cols: int
    box: Box
    cells: list[TableCell] = field(default_factory=list)
    source: str = "pdf"  # "pdf" (text layer) | "ocr"

    def to_grid(self) -> list[list[str]]:
        grid = [["" for _ in range(self.n_cols)] for _ in range(self.n_rows)]
        for c in self.cells:
            if 0 <= c.row < self.n_rows and 0 <= c.col < self.n_cols:
                grid[c.row][c.col] = f"{grid[c.row][c.col]} {c.text}".strip() if grid[c.row][c.col] else c.text
        return grid

    def to_markdown(self, *, rows: Sequence[int] | None = None) -> str:
        """Markdown table; hàng 0 làm header. `rows` để cắt bảng dài (luôn kèm header)."""
        grid = self.to_grid()
        if not grid:
            return ""

        def fmt(r: list[str]) -> str:
            return "| " + " | ".join(_md_escape(x) for x in r) + " |"

        header, body = grid[0], grid[1:]
        if rows is not None:
            body = [grid[i] for i in rows if 0 < i < len(grid)]
        lines = [fmt(header), "| " + " | ".join("---" for _ in header) + " |"]
        lines += [fmt(r) for r in body]
        return "\n".join(lines)

    def to_dict(self, page_width: float, page_height: float) -> dict[str, Any]:
        return {
            "n_rows": self.n_rows,
            "n_cols": self.n_cols,
            "source": self.source,
            "cells": [
                {
                    "row": c.row,
                    "col": c.col,
                    "row_span": c.row_span,
                    "col_span": c.col_span,
                    "text": c.text,
                    "bbox": make_bbox(c.box, page_width, page_height) if c.box else None,
                }
                for c in self.cells
            ],
        }


def _md_escape(text: str) -> str:
    return " ".join(text.replace("|", "\\|").split())


# --------------------------------------------------------------------------- PDF (text layer)
def extract_pdf_tables(page: Any, *, min_rows: int = 2, min_cols: int = 2) -> list[TableData]:
    """Dò bảng trên 1 trang PyMuPDF. Lỗi của bộ dò (PDF hỏng/phiên bản cũ) -> trả rỗng, không chặn ingest."""
    try:
        found = page.find_tables()
    except Exception:  # noqa: BLE001 - bộ dò bảng là best-effort
        return []

    tables: list[TableData] = []
    for tab in getattr(found, "tables", []) or []:
        try:
            matrix = tab.extract() or []
        except Exception:  # noqa: BLE001
            continue
        n_rows = len(matrix)
        n_cols = max((len(r) for r in matrix), default=0)
        if n_rows < min_rows or n_cols < min_cols:
            continue
        rows_meta = getattr(tab, "rows", None) or []
        raw_grid: list[list[tuple[str, Box | None]]] = []
        for ri, row in enumerate(matrix):
            row_boxes = getattr(rows_meta[ri], "cells", None) if ri < len(rows_meta) else None
            row_items: list[tuple[str, Box | None]] = []
            for ci, value in enumerate(row):
                cbox_raw = row_boxes[ci] if row_boxes and ci < len(row_boxes) else None
                cbox: Box | None = tuple(float(v) for v in cbox_raw) if cbox_raw else None  # type: ignore[assignment]
                if value is None:  # ô bị gộp (merged) - phần text nằm ở ô gốc
                    row_items.append(("", None))
                    continue
                cell_text = " ".join(str(value).split())
                if not cell_text and cbox is not None and hasattr(page, "get_text"):
                    try:
                        cell_text = " ".join(str(page.get_text("text", clip=cbox) or "").split())
                    except Exception:  # noqa: BLE001
                        cell_text = ""
                row_items.append((cell_text, cbox))
            raw_grid.append(row_items)

        # Loại bỏ các cột rỗng hoàn toàn (do PyMuPDF tách nét kẻ dọc dày 1-2pt thành cột ảo)
        active_cols = [
            ci
            for ci in range(n_cols)
            if any(ci < len(r) and r[ci][0] for r in raw_grid)
        ]
        if len(active_cols) < min_cols:
            continue

        cells: list[TableCell] = []
        for ri, r_items in enumerate(raw_grid):
            for new_ci, old_ci in enumerate(active_cols):
                if old_ci >= len(r_items):
                    continue
                txt, cbox = r_items[old_ci]
                if not txt and cbox is None:
                    continue
                cells.append(TableCell(row=ri, col=new_ci, text=txt, box=cbox))

        if not any(c.text for c in cells):
            continue
        tables.append(
            TableData(
                n_rows=n_rows,
                n_cols=len(active_cols),
                box=tuple(float(v) for v in tab.bbox),  # type: ignore[arg-type]
                cells=cells,
                source="pdf",
            )
        )
    return tables


# --------------------------------------------------------------------------- OCR (heuristic)
def _column_bands(rows: Sequence[Sequence[TextLine]], gap: float) -> list[tuple[float, float]]:
    """Hợp các khoảng [x0, x1] chồng lấn (cho phép hở < `gap`) -> các dải cột."""
    intervals = sorted((ln.x0, ln.x1) for row in rows for ln in row)
    bands: list[list[float]] = []
    for x0, x1 in intervals:
        if bands and x0 <= bands[-1][1] + gap:
            bands[-1][1] = max(bands[-1][1], x1)
        else:
            bands.append([x0, x1])
    return [(b[0], b[1]) for b in bands]


def _band_index(line: TextLine, bands: Sequence[tuple[float, float]]) -> int:
    cx = (line.x0 + line.x1) / 2
    for i, (b0, b1) in enumerate(bands):
        if b0 <= cx <= b1:
            return i
    return min(range(len(bands)), key=lambda i: min(abs(cx - bands[i][0]), abs(cx - bands[i][1])))


def _build_ocr_table(rows: Sequence[Sequence[TextLine]], min_cols: int, gap: float) -> TableData | None:
    bands = _column_bands(rows, gap)
    if len(bands) < min_cols:
        return None
    cells: list[TableCell] = []
    multi_cell_rows = 0
    for ri, row in enumerate(rows):
        by_col: dict[int, list[TextLine]] = {}
        for ln in row:
            by_col.setdefault(_band_index(ln, bands), []).append(ln)
        if len(by_col) >= min_cols:
            multi_cell_rows += 1
        for ci, parts in sorted(by_col.items()):
            cells.append(
                TableCell(
                    row=ri,
                    col=ci,
                    text=" ".join(p.text for p in parts),
                    box=union_box(p.box for p in parts),
                )
            )
    # Đa số hàng phải thực sự trải trên nhiều cột, tránh nhận nhầm đoạn văn 2 mảnh là bảng.
    if multi_cell_rows < max(2, int(0.6 * len(rows) + 0.5)):
        return None
    return TableData(
        n_rows=len(rows),
        n_cols=len(bands),
        box=union_box(c.box for c in cells if c.box),
        cells=cells,
        source="ocr",
    )


def detect_tables_from_lines(
    lines: Sequence[TextLine],
    *,
    min_rows: int = 3,
    min_cols: int = 2,
    max_row_gap_factor: float = 2.5,
    col_gap_factor: float = 0.35,
) -> tuple[list[TableData], list[TextLine]]:
    """Tách các vùng bảng khỏi danh sách dòng OCR.

    Trả `(tables, remaining_lines)`; `remaining_lines` là các dòng không thuộc bảng nào (để gộp đoạn).
    Cho phép tối đa 1-2 dòng con chỉ có 1 ô (wrapped cell hoặc đề mục nhóm trong BCTC) xen giữa
    các dòng nhiều cột nếu khoảng cách dọc nhỏ, tránh làm đứt bảng tài chính.
    """
    if not lines:
        return [], []
    rows = group_rows(lines)
    med_h = median([ln.height for ln in lines if ln.height > 0] or [10.0])
    max_gap = max_row_gap_factor * med_h
    col_gap = max(2.0, col_gap_factor * med_h)

    tables: list[TableData] = []
    consumed: set[int] = set()

    def try_run(run: list[int]) -> None:
        # Cắt bỏ các dòng 1 ô dư ở đầu/cuối run
        while run and len(rows[run[0]]) < min_cols:
            run.pop(0)
        while run and len(rows[run[-1]]) < min_cols:
            run.pop()
        if len(run) < min_rows:
            return
        table = _build_ocr_table([rows[i] for i in run], min_cols, col_gap)
        if table is not None:
            tables.append(table)
            consumed.update(run)

    run: list[int] = []
    for i, row in enumerate(rows):
        is_multi = len(row) >= min_cols
        # Cho phép dòng 1 ô ngắn (chữ xuống dòng trong ô bảng) nằm sát dòng trước
        is_wrapped_cell = (
            not is_multi
            and bool(run)
            and len(row) == 1
            and (min(x.y0 for x in row) - max(x.y1 for x in rows[run[-1]])) <= 1.2 * med_h
            and i + 1 < len(rows)
            and len(rows[i + 1]) >= min_cols
        )
        if (is_multi or is_wrapped_cell) and run:
            prev = rows[run[-1]]
            gap = min(x.y0 for x in row) - max(x.y1 for x in prev)
            if gap > max_gap:
                try_run(run)
                run = []
        if is_multi or is_wrapped_cell:
            run.append(i)
        else:
            try_run(run)
            run = []
    try_run(run)

    remaining = [ln for i, row in enumerate(rows) if i not in consumed for ln in row]
    return tables, remaining

