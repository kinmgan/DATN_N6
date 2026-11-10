"""OCR / trích xuất văn bản - dùng chung cho kho tri thức (văn bản pháp lý) và hồ sơ doanh nghiệp.

Luồng xử lý:
- PDF: đọc text layer bằng PyMuPDF (giữ trang + bounding box + bảng). Trang nào gần như không có chữ
  (PDF scan / trang chụp) thì dựng ảnh trang và chạy model OCR - PDF lai (vừa text vừa scan) vẫn ổn.
- Ảnh (PNG/JPEG/TIFF nhiều trang/BMP): OCR toàn bộ.
- text/*: tách đoạn theo dòng trống.

Model OCR mặc định: PaddleOCR 3.x (nạp lười 1 lần/tiến trình, chỉ ở worker). Thay model bằng cách viết
class theo `OcrModel` và truyền vào `get_ocr_engine(model=...)`.

Kết quả chuẩn hóa: `OcrResult.to_raw_document()` -> JSON "raw text" có tọa độ (xem `RAW_SCHEMA_VERSION`),
được `IngestionService` lưu vào object storage cạnh bản `.txt`.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.exceptions import UnsupportedDocumentError
from app.infrastructure.document_processing.layout import (
    Box,
    TextLine,
    box_center_inside,
    clamp_box,
    group_lines_into_paragraphs,
    make_bbox,
    normalize_bbox,
    polygon_to_box,
    scale_box,
)
from app.infrastructure.document_processing.table_parser import (
    TableData,
    detect_tables_from_lines,
    extract_pdf_tables,
)

logger = logging.getLogger(__name__)

RAW_SCHEMA_VERSION = "1.0"

IMAGE_MIME_TYPES: dict[str, str] = {
    "image/png": "png",
    "image/jpeg": "jpeg",
    "image/jpg": "jpeg",
    "image/tiff": "tiff",
    "image/bmp": "bmp",
}


# =========================================================================== data model
@dataclass(slots=True)
class OcrBlock:
    page_number: int  # bắt đầu từ 1
    paragraph_index: int  # thứ tự khối trong trang, bắt đầu từ 0
    text: str  # với bảng: Markdown của bảng
    bbox: dict | None = None  # {"x0","y0","x1","y1","page_width","page_height"} - đơn vị point
    block_type: str = "text"  # "text" | "table"
    confidence: float | None = None  # trung bình độ tin cậy OCR (None với text layer)
    source: str = "text_layer"  # "text_layer" | "ocr" | "plain"
    table: TableData | None = None


@dataclass(slots=True)
class OcrPage:
    page_number: int
    width: float | None = None
    height: float | None = None
    extraction: str = "text_layer"  # "text_layer" | "ocr" | "plain" | "skipped"
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class OcrResult:
    page_count: int
    blocks: list[OcrBlock] = field(default_factory=list)
    pages: list[OcrPage] = field(default_factory=list)
    engine: str = ""

    @property
    def full_text(self) -> str:
        return "\n\n".join(b.text for b in self.blocks)

    def to_raw_document(self) -> dict[str, Any]:
        """Chuẩn hóa raw text + tọa độ thành JSON ổn định để lưu trữ / hiển thị trích dẫn."""
        pages = {p.page_number: p for p in self.pages}
        by_page: dict[int, list[OcrBlock]] = {}
        for b in self.blocks:
            by_page.setdefault(b.page_number, []).append(b)

        out_pages: list[dict[str, Any]] = []
        for pno in range(1, self.page_count + 1):
            meta = pages.get(pno) or OcrPage(page_number=pno, extraction="plain")
            blocks = sorted(by_page.get(pno, []), key=lambda b: b.paragraph_index)
            out_pages.append(
                {
                    "page_number": pno,
                    "width": meta.width,
                    "height": meta.height,
                    "extraction": meta.extraction,
                    "warnings": list(meta.warnings),
                    "blocks": [_block_to_dict(b) for b in blocks],
                }
            )

        return {
            "schema_version": RAW_SCHEMA_VERSION,
            "engine": self.engine,
            "page_count": self.page_count,
            "coordinate_system": {
                "unit": "pt",
                "origin": "top-left",
                "bbox": "x0,y0,x1,y1 theo kích thước trang gốc",
                "bbox_norm": "x0,y0,x1,y1 chia cho page_width/page_height (0..1)",
            },
            "stats": {
                "blocks": len(self.blocks),
                "tables": sum(1 for b in self.blocks if b.block_type == "table"),
                "ocr_pages": sum(1 for p in self.pages if p.extraction == "ocr"),
                "chars": sum(len(b.text) for b in self.blocks),
            },
            "pages": out_pages,
        }


def _block_to_dict(b: OcrBlock) -> dict[str, Any]:
    d: dict[str, Any] = {
        "block_id": f"p{b.page_number}-b{b.paragraph_index}",
        "type": b.block_type,
        "paragraph_index": b.paragraph_index,
        "source": b.source,
        "text": b.text,
        "confidence": b.confidence,
        "bbox": b.bbox,
        "bbox_norm": normalize_bbox(b.bbox),
    }
    if b.table is not None:
        w = (b.bbox or {}).get("page_width") or 0
        h = (b.bbox or {}).get("page_height") or 0
        d["table"] = b.table.to_dict(w, h)
    return d


# =========================================================================== model OCR
@dataclass(slots=True)
class PageImage:
    """Ảnh trang RGB/RGBA/Gray dạng bytes thô (từ PyMuPDF Pixmap) - không bắt buộc numpy ở tầng này."""

    width: int
    height: int
    channels: int
    samples: bytes


class OcrModel(Protocol):
    name: str

    def recognize(self, image: PageImage) -> list[TextLine]:
        """Trả các dòng chữ với tọa độ PIXEL của ảnh đầu vào."""
        ...


class PaddleOcrModel:
    """PaddleOCR 3.x (PP-OCRv5). Nạp model lười ở lần gọi đầu; `predict` được khóa vì không thread-safe."""

    name = "paddleocr"

    def __init__(self, lang: str = "vi", device: str = "cpu"):
        self.lang = lang
        self.device = device
        self._ocr: Any = None
        self._lock = threading.Lock()

    def _load(self) -> Any:
        if self._ocr is not None:
            return self._ocr
        try:
            from paddleocr import PaddleOCR
        except Exception as e:  # ImportError hoặc lỗi khởi tạo paddle
            raise UnsupportedDocumentError(
                "Chưa cài PaddleOCR cho OCR ảnh/PDF scan. Cài: pip install '.[ocr]'"
            ) from e
        try:
            self._ocr = PaddleOCR(
                lang=self.lang,
                device=self.device,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=True,
            )
        except Exception as e:
            raise UnsupportedDocumentError(f"Không khởi tạo được PaddleOCR: {e}") from e
        logger.info("ocr_model_loaded", extra={"engine": self.name, "lang": self.lang, "device": self.device})
        return self._ocr

    def recognize(self, image: PageImage) -> list[TextLine]:
        import numpy as np

        arr = np.frombuffer(image.samples, dtype=np.uint8).reshape(image.height, image.width, image.channels)
        if image.channels == 1:
            arr = np.repeat(arr, 3, axis=2)
        elif image.channels == 4:
            arr = arr[:, :, :3]
        arr = np.ascontiguousarray(arr[:, :, ::-1])  # RGB -> BGR (chuẩn OpenCV của Paddle)

        with self._lock:
            ocr = self._load()
            results = ocr.predict(arr)

        lines: list[TextLine] = []
        for res in results or []:
            data = _paddle_result_dict(res)
            texts = list(data.get("rec_texts") or [])
            scores = list(data.get("rec_scores") or [])
            boxes = data.get("rec_boxes")
            polys = data.get("rec_polys") or data.get("dt_polys")
            for i, text in enumerate(texts):
                if not text or not str(text).strip():
                    continue
                if boxes is not None and i < len(boxes):
                    box: Box = tuple(float(v) for v in list(boxes[i])[:4])  # type: ignore[assignment]
                elif polys is not None and i < len(polys):
                    box = polygon_to_box(polys[i])
                else:
                    continue
                conf = float(scores[i]) if i < len(scores) else None
                lines.append(TextLine(text=str(text).strip(), box=box, confidence=conf))
        return lines


def _paddle_result_dict(res: Any) -> dict[str, Any]:
    """PaddleOCR 3.x trả `OCRResult` (dict-like); một số bản bọc trong `.json["res"]`."""
    if isinstance(res, dict) and ("rec_texts" in res or "rec_boxes" in res):
        return res
    payload = getattr(res, "json", None)
    if isinstance(payload, dict):
        return payload.get("res", payload)
    return {}


@lru_cache
def get_paddle_model(lang: str, device: str) -> PaddleOcrModel:
    return PaddleOcrModel(lang=lang, device=device)


# =========================================================================== engines
class OcrEngine(Protocol):
    def supports(self, mime_type: str) -> bool: ...
    async def extract(self, data: bytes, mime_type: str) -> OcrResult: ...


@dataclass(slots=True)
class OcrOptions:
    dpi: int = 200
    max_image_side: int = 4000
    min_confidence: float = 0.5
    min_text_chars_per_page: int = 20
    max_ocr_pages: int = 300
    detect_tables: bool = True

    @classmethod
    def from_settings(cls) -> OcrOptions:
        s = get_settings()
        return cls(
            dpi=s.ocr_render_dpi,
            max_image_side=s.ocr_max_image_side,
            min_confidence=s.ocr_min_confidence,
            min_text_chars_per_page=s.ocr_min_text_chars_per_page,
            max_ocr_pages=s.ocr_max_pages,
            detect_tables=s.ocr_detect_tables,
        )


class _PageBlock:
    """Khối trung gian trước khi đánh `paragraph_index`."""

    __slots__ = ("box", "text", "block_type", "confidence", "table")

    def __init__(self, box: Box, text: str, block_type: str = "text", confidence=None, table=None):
        self.box = box
        self.text = text
        self.block_type = block_type
        self.confidence = confidence
        self.table = table


def _table_block(t: TableData) -> _PageBlock:
    return _PageBlock(t.box, t.to_markdown(), "table", None, t)


def _merge_tables_into_flow(text_blocks: list[_PageBlock], tables: list[_PageBlock]) -> list[_PageBlock]:
    """Chèn bảng vào luồng đọc theo vị trí dọc, giữ nguyên thứ tự đọc của text layer."""
    out = list(text_blocks)
    for t in sorted(tables, key=lambda b: b.box[1]):
        idx = next((i for i, b in enumerate(out) if b.block_type == "text" and b.box[1] > t.box[1]), len(out))
        out.insert(idx, t)
    return out


class _DocumentExtractor:
    """Xử lý từng trang của tài liệu PyMuPDF: text layer -> (nếu thiếu chữ) OCR ảnh trang."""

    def __init__(self, model: OcrModel | None, opts: OcrOptions):
        self.model = model
        self.opts = opts

    # ---- text layer -------------------------------------------------------
    def text_layer_blocks(self, page: Any) -> list[_PageBlock]:
        tables = extract_pdf_tables(page) if self.opts.detect_tables else []
        table_boxes = [t.box for t in tables]
        text_blocks: list[_PageBlock] = []
        for x0, y0, x1, y1, text, _no, btype in page.get_text("blocks"):
            text = (text or "").strip()
            if btype != 0 or not text:
                continue
            box = (float(x0), float(y0), float(x1), float(y1))
            if any(box_center_inside(box, tb) for tb in table_boxes):
                continue  # chữ trong bảng đã nằm trong TableData
            text_blocks.append(_PageBlock(box, text))
        return _merge_tables_into_flow(text_blocks, [_table_block(t) for t in tables])

    # ---- OCR ----------------------------------------------------------------
    def render(self, page: Any, *, native: bool = False) -> tuple[PageImage, float, float]:
        import pymupdf

        rect = page.rect
        zoom = self.opts.dpi / 72.0
        if native:  # ảnh gốc: giữ độ phân giải thật của ảnh thay vì DPI cấu hình
            try:
                imgs = page.get_images(full=True)
                if imgs and rect.width > 0:
                    zoom = float(imgs[0][2]) / rect.width
            except Exception:  # noqa: BLE001
                pass
        longest = max(rect.width, rect.height) * zoom
        if longest > self.opts.max_image_side:
            zoom *= self.opts.max_image_side / longest
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False, colorspace=pymupdf.csRGB)
        image = PageImage(width=pix.width, height=pix.height, channels=pix.n, samples=bytes(pix.samples))
        return image, rect.width / max(1, pix.width), rect.height / max(1, pix.height)

    def ocr_blocks(self, page: Any, *, native: bool = False) -> list[_PageBlock]:
        if self.model is None:
            raise UnsupportedDocumentError("OCR đang tắt (OCR_ENGINE=none) - không đọc được trang ảnh/scan.")
        image, sx, sy = self.render(page, native=native)
        w, h = page.rect.width, page.rect.height
        lines = [
            TextLine(ln.text, clamp_box(scale_box(ln.box, sx, sy), w, h), ln.confidence)
            for ln in self.model.recognize(image)
            if ln.text.strip() and (ln.confidence is None or ln.confidence >= self.opts.min_confidence)
        ]
        if self.opts.detect_tables:
            tables, rest = detect_tables_from_lines(lines)
        else:
            tables, rest = [], lines
        blocks = [_PageBlock(p.box, p.text, "text", p.confidence) for p in group_lines_into_paragraphs(rest)]
        for t in tables:
            b = _table_block(t)
            confs = [ln.confidence for ln in lines if ln.confidence is not None and box_center_inside(ln.box, t.box)]
            b.confidence = round(sum(confs) / len(confs), 4) if confs else None
            blocks.append(b)
        return sorted(blocks, key=lambda b: (round(b.box[1], 1), b.box[0]))

    # ---- document -------------------------------------------------------------
    def extract(self, doc: Any, *, force_ocr: bool, engine_name: str) -> OcrResult:
        blocks: list[OcrBlock] = []
        pages: list[OcrPage] = []
        ocr_pages = 0
        for page in doc:
            pno = page.number + 1
            w, h = float(page.rect.width), float(page.rect.height)
            meta = OcrPage(page_number=pno, width=round(w, 2), height=round(h, 2))
            page_blocks: list[_PageBlock] = [] if force_ocr else self.text_layer_blocks(page)
            source = "text_layer"
            n_chars = sum(len(b.text) for b in page_blocks)

            if force_ocr or n_chars < self.opts.min_text_chars_per_page:
                if ocr_pages >= self.opts.max_ocr_pages:
                    meta.warnings.append(f"Vượt giới hạn {self.opts.max_ocr_pages} trang OCR, bỏ qua OCR.")
                else:
                    try:
                        ocr_result = self.ocr_blocks(page, native=force_ocr)
                        ocr_pages += 1
                        if sum(len(b.text) for b in ocr_result) >= n_chars:
                            page_blocks, source = ocr_result, "ocr"
                    except UnsupportedDocumentError as e:
                        meta.warnings.append(str(e))
                        logger.warning("ocr_page_skipped", extra={"page": pno, "reason": str(e)})

            meta.extraction = source if page_blocks else "skipped"
            for idx, b in enumerate(page_blocks):
                blocks.append(
                    OcrBlock(
                        page_number=pno,
                        paragraph_index=idx,
                        text=b.text,
                        bbox=make_bbox(b.box, w, h),
                        block_type=b.block_type,
                        confidence=b.confidence,
                        source=source,
                        table=b.table,
                    )
                )
            pages.append(meta)

        page_count = doc.page_count
        if page_count and not blocks:
            reasons = "; ".join(dict.fromkeys(w for p in pages for w in p.warnings))
            raise UnsupportedDocumentError(
                "Không trích xuất được văn bản (PDF scan/ảnh trống)." + (f" Chi tiết: {reasons}" if reasons else "")
            )
        engine = engine_name if ocr_pages == 0 or self.model is None else f"{engine_name}+{self.model.name}"
        return OcrResult(page_count=page_count, blocks=blocks, pages=pages, engine=engine)


class PdfEngine:
    """PDF: text layer + bảng (PyMuPDF), tự OCR các trang scan."""

    def __init__(self, model: OcrModel | None = None, opts: OcrOptions | None = None):
        self._extractor = _DocumentExtractor(model, opts or OcrOptions())

    def supports(self, mime_type: str) -> bool:
        return mime_type == "application/pdf"

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        return await asyncio.to_thread(self._extract_sync, data)

    def _extract_sync(self, data: bytes) -> OcrResult:
        import pymupdf

        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as e:
            raise UnsupportedDocumentError(f"PDF hỏng hoặc không đọc được: {e}") from e
        with doc:
            return self._extractor.extract(doc, force_ocr=False, engine_name="pymupdf")


# Giữ tên cũ cho mã đang import.
PdfTextEngine = PdfEngine


class ImageEngine:
    """Ảnh chụp/scan (PNG, JPEG, TIFF nhiều trang, BMP) -> OCR toàn bộ."""

    def __init__(self, model: OcrModel | None = None, opts: OcrOptions | None = None):
        self._extractor = _DocumentExtractor(model, opts or OcrOptions())

    def supports(self, mime_type: str) -> bool:
        return mime_type in IMAGE_MIME_TYPES

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        return await asyncio.to_thread(self._extract_sync, data, mime_type)

    def _extract_sync(self, data: bytes, mime_type: str) -> OcrResult:
        import pymupdf

        try:
            doc = pymupdf.open(stream=data, filetype=IMAGE_MIME_TYPES[mime_type])
        except Exception as e:
            raise UnsupportedDocumentError(f"Ảnh hỏng hoặc không đọc được: {e}") from e
        with doc:
            return self._extractor.extract(doc, force_ocr=True, engine_name="image")


class PlainTextEngine:
    def supports(self, mime_type: str) -> bool:
        return mime_type.startswith("text/")

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        text = data.decode("utf-8", errors="replace")
        paras = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
        return OcrResult(
            page_count=1,
            blocks=[
                OcrBlock(page_number=1, paragraph_index=i, text=p, source="plain") for i, p in enumerate(paras)
            ],
            pages=[OcrPage(page_number=1, extraction="plain")],
            engine="plain",
        )


class CompositeOcrEngine:
    def __init__(self, engines: list[OcrEngine]):
        self._engines = engines

    def supports(self, mime_type: str) -> bool:
        return any(e.supports(_base_mime(mime_type)) for e in self._engines)

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        mime = _base_mime(mime_type)
        for e in self._engines:
            if e.supports(mime):
                return await e.extract(data, mime)
        raise UnsupportedDocumentError(f"Chưa hỗ trợ định dạng {mime_type}")


def _base_mime(mime_type: str) -> str:
    """'text/plain; charset=utf-8' -> 'text/plain'."""
    return (mime_type or "").split(";", 1)[0].strip().lower()


def get_ocr_engine(model: OcrModel | None = None, opts: OcrOptions | None = None) -> OcrEngine:
    """Engine tổng hợp theo cấu hình. `model` để tiêm model OCR khác (hoặc model giả trong test)."""
    s = get_settings()
    if model is None and s.ocr_engine == "paddle":
        model = get_paddle_model(s.ocr_lang, s.ocr_device)
    opts = opts or OcrOptions.from_settings()
    return CompositeOcrEngine([PdfEngine(model, opts), ImageEngine(model, opts), PlainTextEngine()])
