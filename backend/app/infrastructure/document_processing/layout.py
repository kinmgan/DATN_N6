"""Helper hình học & bố cục trang dùng chung cho mọi engine trích xuất.

Quy ước tọa độ (chuẩn hóa cho toàn hệ thống, phục vụ trích dẫn NFR-004):
- Hệ tọa độ của TRANG gốc, đơn vị point (1/72 inch), gốc (0, 0) ở góc TRÊN-TRÁI, trục y hướng xuống.
  Kết quả OCR theo pixel được quy đổi về point bằng `scale = page_width / image_width`.
- `bbox` = {"x0","y0","x1","y1","page_width","page_height"} (tương thích ngược với chunker/DB)
  kèm `bbox_norm` = [x0, y0, x1, y1] chia theo kích thước trang (0..1) để frontend vẽ highlight
  không phụ thuộc DPI.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

_SECTION_START_RE = re.compile(
    r"^\s*(?:"
    r"(?:dieu|điều|khoan|khoản|muc|mục|chuong|chương|phan|phần)\s+(?:\d+|(?-i:[IVXLC]{1,6})\b)"
    r"|(?:[IVXLC]{1,6}|\d{1,3})\s*[\.\)]\s+\S"
    r"|[a-zđ]\s*\)\s+\S"
    r")",
    re.IGNORECASE,
)

Box = tuple[float, float, float, float]  # (x0, y0, x1, y1)


@dataclass(slots=True)
class TextLine:
    """Một dòng/đoạn chữ nguyên tử (từ OCR hoặc text layer), tọa độ theo point của trang."""

    text: str
    box: Box
    confidence: float | None = None

    @property
    def x0(self) -> float:
        return self.box[0]

    @property
    def y0(self) -> float:
        return self.box[1]

    @property
    def x1(self) -> float:
        return self.box[2]

    @property
    def y1(self) -> float:
        return self.box[3]

    @property
    def height(self) -> float:
        return max(0.0, self.box[3] - self.box[1])

    @property
    def y_center(self) -> float:
        return (self.box[1] + self.box[3]) / 2


# --------------------------------------------------------------------------- bbox helpers
def union_box(boxes: Iterable[Box]) -> Box:
    bs = list(boxes)
    if not bs:
        raise ValueError("union_box cần ít nhất 1 box")
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def polygon_to_box(points: Sequence[Sequence[float]]) -> Box:
    """Đa giác 4 điểm (OCR xoay nhẹ) -> hình chữ nhật bao trục."""
    xs = [float(p[0]) for p in points]
    ys = [float(p[1]) for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def scale_box(box: Box, sx: float, sy: float | None = None) -> Box:
    sy = sx if sy is None else sy
    return (box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy)


def clamp_box(box: Box, width: float, height: float) -> Box:
    x0, y0, x1, y1 = box
    return (
        min(max(x0, 0.0), width),
        min(max(y0, 0.0), height),
        min(max(x1, 0.0), width),
        min(max(y1, 0.0), height),
    )


def unrotate_box(box: Box, angle_cw: int, orig_width: float, orig_height: float) -> Box:
    """Ánh xạ ngược bbox từ hệ tọa độ ảnh đã xoay `angle_cw` độ (theo chiều kim đồng hồ) về trang gốc."""
    angle = angle_cw % 360
    x0, y0, x1, y1 = box
    if angle == 0:
        out = box
    elif angle == 90:
        # Forward 90° CW: (x', y') = (H - y, x) -> Inverse: (x, y) = (y', H - x')
        out = (y0, orig_height - x1, y1, orig_height - x0)
    elif angle == 180:
        out = (orig_width - x1, orig_height - y1, orig_width - x0, orig_height - y0)
    elif angle == 270:
        # Forward 270° CW (90° CCW): (x', y') = (y, W - x) -> Inverse: (x, y) = (W - y', x')
        out = (orig_width - y1, x0, orig_width - y0, x1)
    else:
        raise ValueError(f"Góc xoay không hỗ trợ: {angle_cw} (chỉ hỗ trợ 0, 90, 180, 270)")
    return clamp_box(out, orig_width, orig_height)


def box_center_inside(inner: Box, outer: Box, tolerance: float = 1.0) -> bool:
    cx, cy = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return (
        outer[0] - tolerance <= cx <= outer[2] + tolerance and outer[1] - tolerance <= cy <= outer[3] + tolerance
    )


def make_bbox(box: Box, page_width: float, page_height: float) -> dict[str, Any]:
    """Định dạng bbox chuẩn lưu vào `OcrBlock.bbox` / `document_chunks.bounding_boxes`."""
    x0, y0, x1, y1 = clamp_box(box, page_width, page_height)
    return {
        "x0": round(x0, 2),
        "y0": round(y0, 2),
        "x1": round(x1, 2),
        "y1": round(y1, 2),
        "page_width": round(page_width, 2),
        "page_height": round(page_height, 2),
    }


def normalize_bbox(bbox: dict[str, Any] | None) -> list[float] | None:
    """bbox tuyệt đối -> [x0, y0, x1, y1] trong khoảng 0..1."""
    if not bbox:
        return None
    w, h = bbox.get("page_width") or 0, bbox.get("page_height") or 0
    if w <= 0 or h <= 0:
        return None
    return [
        round(bbox["x0"] / w, 5),
        round(bbox["y0"] / h, 5),
        round(bbox["x1"] / w, 5),
        round(bbox["y1"] / h, 5),
    ]


# --------------------------------------------------------------------------- reading order
def _vertical_overlap_ratio(a: TextLine, b: TextLine) -> float:
    inter = min(a.y1, b.y1) - max(a.y0, b.y0)
    if inter <= 0:
        return 0.0
    return inter / max(1e-6, min(a.height, b.height))


def group_rows(lines: Sequence[TextLine], *, min_overlap: float = 0.5) -> list[list[TextLine]]:
    """Gom các dòng cùng hàng ngang (chồng lấn theo trục y), mỗi hàng sắp trái -> phải."""
    rows: list[list[TextLine]] = []
    for ln in sorted(lines, key=lambda line: (line.y_center, line.x0)):
        if rows:
            last = rows[-1]
            anchor = TextLine("", union_box(x.box for x in last))
            if _vertical_overlap_ratio(anchor, ln) >= min_overlap:
                last.append(ln)
                continue
        rows.append([ln])
    return [sorted(r, key=lambda line: line.x0) for r in rows]


def sort_reading_order(lines: Sequence[TextLine]) -> list[TextLine]:
    """Thứ tự đọc trên-xuống, trái-sang-phải (đủ cho văn bản hành chính/pháp lý 1 cột)."""
    return [ln for row in group_rows(lines) for ln in row]


def group_lines_into_paragraphs(
    lines: Sequence[TextLine], *, gap_factor: float = 0.9, indent_tolerance: float = 0.6
) -> list[TextLine]:
    """Gộp các dòng liền kề thành đoạn văn.

    Hai hàng thuộc cùng đoạn khi khoảng trống dọc < `gap_factor` * chiều cao dòng trung vị và
    chúng chồng lấn theo trục x. Các mảnh cùng hàng được nối bằng khoảng trắng.
    """
    if not lines:
        return []
    rows = group_rows(lines)
    row_lines = [
        TextLine(
            text=" ".join(x.text for x in r),
            box=union_box(x.box for x in r),
            confidence=_mean_conf(r),
        )
        for r in rows
    ]
    med_h = median([r.height for r in row_lines if r.height > 0] or [10.0])

    paragraphs: list[list[TextLine]] = [[row_lines[0]]]
    for prev, cur in zip(row_lines, row_lines[1:], strict=False):
        gap = cur.y0 - prev.y1
        x_overlap = min(prev.x1, cur.x1) - max(prev.x0, cur.x0)
        starts_new_section = bool(_SECTION_START_RE.match(cur.text))
        same_para = (
            not starts_new_section
            and gap < gap_factor * med_h
            and x_overlap > -indent_tolerance * med_h
        )
        if same_para:
            paragraphs[-1].append(cur)
        else:
            paragraphs.append([cur])

    return [
        TextLine(
            text="\n".join(x.text for x in p),
            box=union_box(x.box for x in p),
            confidence=_mean_conf(p),
        )
        for p in paragraphs
    ]


def _mean_conf(lines: Sequence[TextLine]) -> float | None:
    vals = [x.confidence for x in lines if x.confidence is not None]
    return round(sum(vals) / len(vals), 4) if vals else None

