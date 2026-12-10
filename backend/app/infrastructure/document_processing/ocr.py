"""OCR / trích xuất văn bản - dùng chung cho kho tri thức (văn bản pháp lý) và hồ sơ doanh nghiệp.

Luồng xử lý:
- PDF: đọc text layer bằng PyMuPDF (giữ trang + bounding box + bảng). Trang nào gần như không có chữ
  (PDF scan / trang chụp) thì dựng ảnh trang và chạy model OCR - PDF lai (vừa text vừa scan) vẫn ổn.
- Ảnh (PNG/JPEG/TIFF nhiều trang/BMP): OCR toàn bộ.
- text/*: tách đoạn theo dòng trống.

Model OCR mặc định: RapidOCR (ONNX det) + VietOCR (rec) (nạp lười 1 lần/tiến trình, chỉ ở worker). Thay model
bằng cách viết class theo `OcrModel` và truyền vào `get_ocr_engine(model=...)`.

Kết quả chuẩn hóa: `OcrResult.to_raw_document()` -> JSON "raw text" có tọa độ (xem `RAW_SCHEMA_VERSION`),
được `IngestionService` lưu vào object storage cạnh bản `.txt`.
"""

from __future__ import annotations

import asyncio
import logging
import re
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.exceptions import OcrEngineUnavailableError, UnsupportedDocumentError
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
    unrotate_box,
)
from app.infrastructure.document_processing.table_parser import (
    TableData,
    detect_tables_from_lines,
    extract_pdf_tables,
)

logger = logging.getLogger(__name__)

RAW_SCHEMA_VERSION = "1.1"
ProgressCallback = Callable[[int, int], None]

_CJK_AND_NOISE_RE = re.compile(
    r"[\u2e80-\u2fff\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
    r"★☆※●◆■□▲△▼▽]+"
)
_CA_SIG_RE = re.compile(
    r"(?:digitally\s*signed|oid\.0\.9\.2342|\bdn\s*:|\bmst\s*:\s*\d|"
    r"ký\s+bởi\s*:|ky\s+boi\s*:|chữ\s+ký\s+số|chu\s+ky\s+so|adbe\.pkcs7)",
    re.IGNORECASE | re.DOTALL,
)


class OcrCancelledError(Exception):
    """Tác vụ OCR bị hủy giữa chừng (cooperative cancellation)."""


def _clean_ocr_text(text: str, lang: str = "vi") -> str:
    """Loại bỏ ký tự CJK/nhiễu con dấu khi OCR văn bản tiếng Việt và chuẩn hóa khoảng trắng."""
    if not text:
        return ""
    cleaned = _CJK_AND_NOISE_RE.sub(" ", text) if lang == "vi" else text
    return " ".join(cleaned.split())


def _is_ca_signature_text(text: str) -> bool:
    return bool(_CA_SIG_RE.search(text or ""))


def _is_companion_seal_box(box: Box, sig_boxes: list[Box]) -> bool:
    """Khung tên công ty/con dấu nhỏ nằm ngay cạnh khung chữ ký số CA."""
    bw = box[2] - box[0]
    bh = box[3] - box[1]
    if bw <= 0 or bh <= 0 or bw > 160 or bh > 120:
        return False
    for sb in sig_boxes:
        v_overlap = min(box[3], sb[3]) - max(box[1], sb[1])
        h_gap = max(0.0, max(box[0] - sb[2], sb[0] - box[2]))
        if v_overlap >= -10.0 and h_gap <= 40.0:
            return True
    return False


def _is_narrow_seal_block(box: Box, text: str) -> bool:
    """Khung con dấu/tên đơn vị hẹp nhiều dòng ngắn (vd: 'CONG TY\\nCO PHAN\\nNAM VIET')."""
    bw = box[2] - box[0]
    bh = box[3] - box[1]
    if bw <= 0 or bh <= 0 or bw > 100 or bh > 100 or len(text) > 50:
        return False
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return len(lines) >= 2 and all(len(ln) <= 18 for ln in lines)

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
    # Các số liệu OCR dưới đây chỉ có ý nghĩa khi `extraction == "ocr"`.
    rotation_applied: int = 0  # góc đã tự xoay theo chiều kim đồng hồ: 0 | 90 | 270
    confidence: float | None = None  # trung bình điểm khối, trọng số theo số ký tự
    kept_lines: int | None = None
    dropped_lines: int | None = None  # dòng bị bỏ vì điểm dưới `min_confidence`
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)


def _weighted_confidence(items: Sequence[tuple[float | None, int]]) -> float | None:
    """Trung bình điểm theo trọng số số ký tự; bỏ phần tử không có điểm."""
    scored = [(conf, weight) for conf, weight in items if conf is not None and weight > 0]
    total = sum(weight for _, weight in scored)
    if not total:
        return None
    return round(sum(conf * weight for conf, weight in scored) / total, 4)


def evaluate_page_review(page: OcrPage, *, conf_threshold: float, dropped_ratio: float) -> list[str]:
    """Lý do một trang "Cần kiểm tra". Bằng đúng ngưỡng thì chưa tính là kém."""
    reasons: list[str] = []
    if page.extraction == "ocr" and page.confidence is not None and page.confidence < conf_threshold:
        reasons.append("LOW_CONFIDENCE")
    total_lines = (page.kept_lines or 0) + (page.dropped_lines or 0)
    if total_lines and (page.dropped_lines or 0) / total_lines > dropped_ratio:
        reasons.append("MANY_DROPPED_LINES")
    if page.extraction == "skipped":
        reasons.append("PAGE_SKIPPED")
    if page.warnings:
        reasons.append("OCR_WARNING")
    return reasons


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
                    "rotation_applied": meta.rotation_applied,
                    "confidence": meta.confidence,
                    "kept_lines": meta.kept_lines,
                    "dropped_lines": meta.dropped_lines,
                    "needs_review": meta.needs_review,
                    "review_reasons": list(meta.review_reasons),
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
                # Điểm tài liệu chỉ tính trên các trang OCR, trọng số theo số ký tự.
                "confidence": _weighted_confidence(
                    [
                        (p.confidence, sum(len(b.text) for b in by_page.get(p.page_number, [])))
                        for p in self.pages
                        if p.extraction == "ocr"
                    ]
                ),
                "rotated_pages": [p.page_number for p in self.pages if p.rotation_applied],
                "review_pages": [p.page_number for p in self.pages if p.needs_review],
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


def remove_red_stamp_hsv(bgr: Any) -> Any:
    """Loại bỏ con dấu đỏ theo kênh HSV + ưu thế kênh đỏ, giữ nguyên chữ đen/xám đè bên dưới."""
    import cv2
    import numpy as np

    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    m1 = cv2.inRange(hsv, np.array([0, 60, 70]), np.array([12, 255, 255]))
    m2 = cv2.inRange(hsv, np.array([165, 60, 70]), np.array([180, 255, 255]))
    red_mask = cv2.bitwise_or(m1, m2)
    b, g, r = cv2.split(bgr)
    red_dom = ((r.astype(np.int16) - np.maximum(g, b).astype(np.int16)) > 35).astype(np.uint8) * 255
    mask = cv2.bitwise_and(red_mask, red_dom)
    dark = (cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) < 95).astype(np.uint8) * 255
    mask = cv2.bitwise_and(mask, cv2.bitwise_not(dark))
    out = bgr.copy()
    out[mask > 0] = (255, 255, 255)
    return out


_VIETOCR_SEQ2SEQ_OFFLINE_CFG: dict[str, Any] = {
    "vocab": (
        "aAàÀảẢãÃáÁạẠăĂằẰẳẲẵẴắẮặẶâÂầẦẩẨẫẪấẤậẬbBcCdDđĐeEèÈẻẺẽẼéÉẹẸêÊềỀểỂễỄếẾệỆ"
        "fFgGhHiIìÌỉỈĩĨíÍịỊjJkKlLmMnNoOòÒỏỎõÕóÓọỌôÔồỒổỔỗỖốỐộỘơƠờỜởỞỡỠớỚợỢpPqQrRsStT"
        "uUùÙủỦũŨúÚụỤưƯừỪửỬữỮứỨựỰvVwWxXyYỳỲỷỶỹỸýÝỵỴzZ0123456789"
        "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~ "
    ),
    "seq_modeling": "seq2seq",
    "backbone": "vgg19_bn",
    "cnn": {
        "ss": [[2, 2], [2, 2], [2, 1], [2, 1], [1, 1]],
        "ks": [[2, 2], [2, 2], [2, 1], [2, 1], [1, 1]],
        "hidden": 256,
        "pretrained": False,
    },
    "transformer": {
        "encoder_hidden": 256,
        "decoder_hidden": 256,
        "img_channel": 256,
        "decoder_embedded": 256,
        "dropout": 0.1,
    },
    "dataset": {"image_height": 32, "image_min_width": 32, "image_max_width": 512},
    "predictor": {"beamsearch": False},
    "quiet": True,
}


def _is_predominantly_vertical(
    boxes: Sequence[Box], *, aspect_ratio: float = 1.5, min_vertical_boxes: int = 3
) -> bool:
    """Kiểm tra đa số khung chữ phát hiện trên trang có bị xoay dọc (90° / 270°) hay không."""
    vert_count = 0
    vert_weight = 0.0
    horiz_weight = 0.0
    for b in boxes:
        bw = max(0.0, b[2] - b[0])
        bh = max(0.0, b[3] - b[1])
        if max(bw, bh) < 15.0:
            continue
        if bh >= aspect_ratio * bw:
            vert_count += 1
            vert_weight += bh
        elif bw >= aspect_ratio * bh:
            horiz_weight += bw
    return vert_count >= min_vertical_boxes and vert_weight > horiz_weight


def _pick_upright_angle_90_or_270(
    bgr: Any, boxes: Sequence[Box], rec: Any, lang: str = "vi", *, max_samples: int = 8
) -> int:
    """Thử xoay 90° CW và 270° CW trên vài dòng mẫu lớn nhất để chọn chiều đọc xuôi (tránh lộn ngược 180°)."""
    import cv2
    from PIL import Image

    h, w = bgr.shape[:2]
    vert_boxes = [b for b in boxes if (b[3] - b[1]) >= 1.5 * max(1.0, b[2] - b[0])]
    vert_boxes.sort(key=lambda b: (b[3] - b[1]), reverse=True)
    samples = vert_boxes[:max_samples]
    if not samples:
        return 90

    crops_90: list[Image.Image] = []
    crops_270: list[Image.Image] = []
    for box in samples:
        x0 = max(0, int(box[0]) - 2)
        y0 = max(0, int(box[1]) - 2)
        x1 = min(w, int(box[2]) + 3)
        y1 = min(h, int(box[3]) + 3)
        if x1 <= x0 or y1 <= y0:
            continue
        patch = bgr[y0:y1, x0:x1, ::-1]
        crops_90.append(Image.fromarray(cv2.rotate(patch, cv2.ROTATE_90_CLOCKWISE)))
        crops_270.append(Image.fromarray(cv2.rotate(patch, cv2.ROTATE_90_COUNTERCLOCKWISE)))

    if not crops_90:
        return 90

    n = len(crops_90)
    texts, probs = rec.predict_batch(crops_90 + crops_270, return_prob=True)

    def _score(slice_texts: Sequence[Any], slice_probs: Sequence[Any]) -> float:
        total = 0.0
        for t, p in zip(slice_texts, slice_probs, strict=False):
            cleaned = _clean_ocr_text(str(t or ""), lang)
            if not cleaned:
                continue
            alnum_len = sum(1 for ch in cleaned if ch.isalnum())
            total += float(p or 0.0) * min(alnum_len, 40)
        return total

    score_90 = _score(texts[:n], probs[:n])
    score_270 = _score(texts[n:], probs[n:])
    return 90 if score_90 >= score_270 else 270


class RapidVietOcrModel:
    """Pipeline OCR tiếng Việt nội bộ: RapidOCR (ONNX det) + VietOCR (vgg_seq2seq/transformer rec).

    Ưu điểm so với PaddleOCR PP-OCRv5 mặc định:
    - Hỗ trợ đầy đủ 52/52 ký tự có dấu tiếng Việt (CER ~0.6% thay vì ~10%).
    - Bước detection chạy ONNX Runtime nhanh hơn ~3-4x trên CPU.
    - Tùy chọn lọc con dấu đỏ HSV trước khi nhận dạng để đọc được chữ ký/chức danh bị dấu đè.
    """

    name = "rapidocr+vietocr"

    def __init__(
        self,
        *,
        vietocr_model: str = "vgg_seq2seq",
        device: str = "cpu",
        remove_red_stamp: bool = True,
        lang: str = "vi",
    ):
        self.vietocr_model = vietocr_model
        self.device = "cuda:0" if str(device).startswith("gpu") else "cpu"
        self.remove_red_stamp = remove_red_stamp
        self.lang = lang
        self._det: Any = None
        self._rec: Any = None
        self._init_error: Exception | None = None
        self._lock = threading.Lock()

    def _load(self) -> tuple[Any, Any]:
        if self._det is not None and self._rec is not None:
            return self._det, self._rec
        if self._init_error is not None:
            raise UnsupportedDocumentError(
                f"Chưa cài hoặc không nạp được RapidOCR / VietOCR: {self._init_error}"
            ) from self._init_error
        try:
            import os
            import tempfile
            from pathlib import Path

            from rapidocr_onnxruntime import RapidOCR
            from vietocr.tool.config import Cfg
            from vietocr.tool.predictor import Predictor
        except Exception as e:
            self._init_error = e
            raise UnsupportedDocumentError(
                f"Chưa cài hoặc không nạp được RapidOCR / VietOCR ({e}). Cài: pip install rapidocr-onnxruntime vietocr"
            ) from e
        try:
            self._det = RapidOCR(use_det=True, use_cls=False, use_rec=False)
            env_weights = (os.environ.get("VIETOCR_WEIGHTS_PATH") or "").strip()
            candidate_paths = [
                *( [Path(env_weights)] if env_weights else [] ),
                Path("/app/.ocr_cache") / f"{self.vietocr_model}.pth",
                Path(tempfile.gettempdir()) / f"{self.vietocr_model}.pth",
            ]
            cached_weights = next((p for p in candidate_paths if p.is_file()), None)
            if self.vietocr_model == "vgg_seq2seq" and cached_weights is not None:
                cfg = Cfg({**_VIETOCR_SEQ2SEQ_OFFLINE_CFG, "weights": str(cached_weights), "device": self.device})
            else:
                cfg = Cfg.load_config_from_name(self.vietocr_model)
                cfg["cnn"]["pretrained"] = False
                cfg["device"] = self.device
            self._rec = Predictor(cfg)
        except Exception as e:
            raise OcrEngineUnavailableError(f"Không khởi tạo được RapidOCR+VietOCR: {e}") from e
        logger.info(
            "ocr_model_loaded",
            extra={"engine": self.name, "vietocr_model": self.vietocr_model, "device": self.device},
        )
        return self._det, self._rec

    def recognize(self, image: PageImage) -> list[TextLine]:
        lines, _ = self.recognize_with_orientation(image)
        return lines

    def recognize_with_orientation(self, image: PageImage) -> tuple[list[TextLine], int]:
        """Nhận dạng văn bản trên ảnh; tự phát hiện và xoay trang 90°/270° về chiều đọc xuôi.

        Trả về `(lines, angle_cw)` với `lines` nằm trong hệ tọa độ pixel của ảnh SAU KHI xoay `angle_cw` độ.
        """
        import cv2
        import numpy as np
        from PIL import Image

        arr = np.frombuffer(image.samples, dtype=np.uint8).reshape(image.height, image.width, image.channels)
        if image.channels == 1:
            arr = np.repeat(arr, 3, axis=2)
        elif image.channels == 4:
            arr = arr[:, :, :3]
        bgr = np.ascontiguousarray(arr[:, :, ::-1])  # RGB -> BGR
        if self.remove_red_stamp:
            bgr = remove_red_stamp_hsv(bgr)

        angle_cw = 0
        with self._lock:
            det, rec = self._load()
            dt_boxes, _ = det(bgr)
            polys = dt_boxes or []
            if not polys:
                return [], 0

            initial_boxes = [polygon_to_box(poly) for poly in polys]
            if _is_predominantly_vertical(initial_boxes):
                angle_cw = _pick_upright_angle_90_or_270(bgr, initial_boxes, rec, self.lang)
                rot_flag = cv2.ROTATE_90_CLOCKWISE if angle_cw == 90 else cv2.ROTATE_90_COUNTERCLOCKWISE
                bgr = cv2.rotate(bgr, rot_flag)
                dt_boxes, _ = det(bgr)
                polys = dt_boxes or []
                if not polys:
                    return [], angle_cw

            h, w = bgr.shape[:2]
            crops: list[Image.Image] = []
            boxes: list[Box] = []
            for poly in polys:
                box = polygon_to_box(poly)
                x0 = max(0, int(box[0]) - 2)
                y0 = max(0, int(box[1]) - 2)
                x1 = min(w, int(box[2]) + 3)
                y1 = min(h, int(box[3]) + 3)
                if x1 <= x0 or y1 <= y0:
                    continue
                crops.append(Image.fromarray(bgr[y0:y1, x0:x1, ::-1]))
                boxes.append(box)
            if not crops:
                return [], angle_cw
            texts, probs = rec.predict_batch(crops, return_prob=True)

        lines: list[TextLine] = []
        for box, text, prob in zip(boxes, texts, probs, strict=False):
            cleaned = _clean_ocr_text(str(text or ""), self.lang)
            if not cleaned:
                continue
            conf = float(prob) if prob is not None else None
            lines.append(TextLine(text=cleaned, box=box, confidence=conf))
        return lines, angle_cw


@lru_cache
def get_rapid_vietocr_model(
    vietocr_model: str = "vgg_seq2seq",
    device: str = "cpu",
    remove_red_stamp: bool = True,
    lang: str = "vi",
) -> RapidVietOcrModel:
    return RapidVietOcrModel(
        vietocr_model=vietocr_model,
        device=device,
        remove_red_stamp=remove_red_stamp,
        lang=lang,
    )


# =========================================================================== engines
class OcrEngine(Protocol):
    def supports(self, mime_type: str) -> bool: ...
    async def extract(
        self,
        data: bytes,
        mime_type: str,
        *,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult: ...


@dataclass(slots=True)
class OcrOptions:
    dpi: int = 200
    max_image_side: int = 4000
    min_confidence: float = 0.5
    min_text_chars_per_page: int = 20
    max_ocr_pages: int = 300
    detect_tables: bool = True
    lang: str = "vi"
    review_confidence_threshold: float = 0.80
    review_dropped_ratio: float = 0.10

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
            lang=s.ocr_lang,
            review_confidence_threshold=s.ocr_review_confidence_threshold,
            review_dropped_ratio=s.ocr_review_dropped_ratio,
        )


@dataclass(slots=True)
class _OcrPageStats:
    rotation: int = 0
    kept_lines: int = 0
    dropped_lines: int = 0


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
        has_drawings = True
        if hasattr(page, "get_drawings"):
            try:
                has_drawings = len(page.get_drawings()) >= 4
            except Exception:  # noqa: BLE001
                has_drawings = True
        raw_tables = extract_pdf_tables(page) if (self.opts.detect_tables and has_drawings) else []
        tables: list[TableData] = []
        sig_boxes: list[Box] = []
        for t in raw_tables:
            if _is_ca_signature_text(t.to_markdown()):
                sig_boxes.append(t.box)
            else:
                tables.append(t)
        table_boxes = [t.box for t in tables]
        raw_candidates: list[tuple[Box, str]] = []
        for x0, y0, x1, y1, text, _no, btype in page.get_text("blocks"):
            text = (text or "").strip()
            if btype != 0 or not text:
                continue
            box = (float(x0), float(y0), float(x1), float(y1))
            if any(box_center_inside(box, tb) for tb in table_boxes):
                continue  # chữ trong bảng đã nằm trong TableData
            if _is_ca_signature_text(text):
                sig_boxes.append(box)
                continue
            raw_candidates.append((box, text))

        filtered = [
            (box, text)
            for box, text in raw_candidates
            if not (sig_boxes and _is_companion_seal_box(box, sig_boxes))
        ]
        # Nếu trang chỉ toàn khung con dấu nhỏ (không đủ chữ của văn bản thật), bỏ khung con dấu để chạy OCR
        non_seal_chars = sum(len(text) for box, text in filtered if not _is_narrow_seal_block(box, text))
        if non_seal_chars < self.opts.min_text_chars_per_page:
            filtered = [(box, text) for box, text in filtered if not _is_narrow_seal_block(box, text)]

        text_blocks = [_PageBlock(box, text) for box, text in filtered]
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

    def ocr_blocks(self, page: Any, *, native: bool = False) -> tuple[list[_PageBlock], _OcrPageStats]:
        if self.model is None:
            raise UnsupportedDocumentError("OCR đang tắt (OCR_ENGINE=none) - không đọc được trang ảnh/scan.")
        image, sx, sy = self.render(page, native=native)
        w, h = float(page.rect.width), float(page.rect.height)

        if hasattr(self.model, "recognize_with_orientation"):
            raw_lines, angle_cw = self.model.recognize_with_orientation(image)
        else:
            raw_lines, angle_cw = self.model.recognize(image), 0

        if angle_cw in (90, 270):
            rot_w, rot_h = h, w
            rot_sx, rot_sy = sy, sx
            logger.info("ocr_page_auto_rotated", extra={"page": getattr(page, "number", 0) + 1, "angle_cw": angle_cw})
        else:
            rot_w, rot_h = w, h
            rot_sx, rot_sy = sx, sy

        lines: list[TextLine] = []
        dropped = 0
        for ln in raw_lines:
            cleaned = _clean_ocr_text(ln.text, self.opts.lang)
            if not cleaned:
                continue
            if ln.confidence is not None and ln.confidence < self.opts.min_confidence:
                dropped += 1
                continue
            lines.append(TextLine(cleaned, clamp_box(scale_box(ln.box, rot_sx, rot_sy), rot_w, rot_h), ln.confidence))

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
        blocks = sorted(blocks, key=lambda b: (round(b.box[1], 1), b.box[0]))

        if angle_cw:
            for b in blocks:
                b.box = unrotate_box(b.box, angle_cw, w, h)
                if b.table is not None:
                    b.table.box = unrotate_box(b.table.box, angle_cw, w, h)
                    for cell in b.table.cells:
                        if cell.box is not None:
                            cell.box = unrotate_box(cell.box, angle_cw, w, h)
        return blocks, _OcrPageStats(rotation=angle_cw, kept_lines=len(lines), dropped_lines=dropped)

    # ---- document -------------------------------------------------------------
    def extract(
        self,
        doc: Any,
        *,
        force_ocr: bool,
        engine_name: str,
        cancel_event: threading.Event | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        blocks: list[OcrBlock] = []
        pages: list[OcrPage] = []
        ocr_pages = 0
        total_pages = doc.page_count
        for page in doc:
            if cancel_event is not None and cancel_event.is_set():
                raise OcrCancelledError("Tác vụ OCR đã bị hủy giữa các trang.")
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
                        ocr_result, stats = self.ocr_blocks(page, native=force_ocr)
                        ocr_pages += 1
                        if sum(len(b.text) for b in ocr_result) >= n_chars:
                            page_blocks, source = ocr_result, "ocr"
                            meta.rotation_applied = stats.rotation
                            meta.kept_lines = stats.kept_lines
                            meta.dropped_lines = stats.dropped_lines
                            meta.confidence = _weighted_confidence(
                                [(b.confidence, len(b.text)) for b in ocr_result]
                            )
                    except (OcrEngineUnavailableError, OcrCancelledError, asyncio.CancelledError):
                        raise
                    except UnsupportedDocumentError as e:
                        meta.warnings.append(str(e))
                        logger.warning("ocr_page_skipped", extra={"page": pno, "reason": str(e)})
                    except Exception as e:  # noqa: BLE001
                        reason = f"{type(e).__name__}: {e}"
                        meta.warnings.append(reason)
                        logger.warning("ocr_page_failed", extra={"page": pno, "reason": reason})

            meta.extraction = source if page_blocks else "skipped"
            meta.review_reasons = evaluate_page_review(
                meta,
                conf_threshold=self.opts.review_confidence_threshold,
                dropped_ratio=self.opts.review_dropped_ratio,
            )
            meta.needs_review = bool(meta.review_reasons)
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
            if on_progress is not None:
                try:
                    on_progress(pno, total_pages)
                except Exception:  # noqa: BLE001
                    pass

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

    async def extract(
        self,
        data: bytes,
        mime_type: str,
        *,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        cancel_event = threading.Event()
        try:
            return await asyncio.to_thread(self._extract_sync, data, cancel_event, on_progress)
        except asyncio.CancelledError:
            cancel_event.set()
            raise

    def _extract_sync(
        self,
        data: bytes,
        cancel_event: threading.Event | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        import pymupdf

        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as e:
            raise UnsupportedDocumentError(f"PDF hỏng hoặc không đọc được: {e}") from e
        with doc:
            return self._extractor.extract(
                doc,
                force_ocr=False,
                engine_name="pymupdf",
                cancel_event=cancel_event,
                on_progress=on_progress,
            )


# Giữ tên cũ cho mã đang import.
PdfTextEngine = PdfEngine


class ImageEngine:
    """Ảnh chụp/scan (PNG, JPEG, TIFF nhiều trang, BMP) -> OCR toàn bộ."""

    def __init__(self, model: OcrModel | None = None, opts: OcrOptions | None = None):
        self._extractor = _DocumentExtractor(model, opts or OcrOptions())

    def supports(self, mime_type: str) -> bool:
        return mime_type in IMAGE_MIME_TYPES

    async def extract(
        self,
        data: bytes,
        mime_type: str,
        *,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        cancel_event = threading.Event()
        try:
            return await asyncio.to_thread(self._extract_sync, data, mime_type, cancel_event, on_progress)
        except asyncio.CancelledError:
            cancel_event.set()
            raise

    def _extract_sync(
        self,
        data: bytes,
        mime_type: str,
        cancel_event: threading.Event | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        import pymupdf

        try:
            doc = pymupdf.open(stream=data, filetype=IMAGE_MIME_TYPES[mime_type])
            if doc.page_count:
                doc.load_page(0)
        except Exception as e:
            raise UnsupportedDocumentError(f"Ảnh hỏng hoặc không đọc được: {e}") from e
        with doc:
            return self._extractor.extract(
                doc,
                force_ocr=True,
                engine_name="image",
                cancel_event=cancel_event,
                on_progress=on_progress,
            )


class PlainTextEngine:
    def supports(self, mime_type: str) -> bool:
        return mime_type.startswith("text/")

    async def extract(
        self,
        data: bytes,
        mime_type: str,
        *,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        text = data.decode("utf-8", errors="replace")
        paras = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
        if on_progress is not None:
            try:
                on_progress(1, 1)
            except Exception:  # noqa: BLE001
                pass
        return OcrResult(
            page_count=1,
            blocks=[
                OcrBlock(page_number=1, paragraph_index=i, text=p, source="plain") for i, p in enumerate(paras)
            ],
            pages=[OcrPage(page_number=1, extraction="plain")],
            engine="plain",
        )


_WORD_MIMES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
}


class WordEngine:
    """Trích xuất văn bản từ DOCX/DOC bằng python-docx.

    Mỗi paragraph trong tài liệu Word được ánh xạ thành một OcrBlock (page_number=1).
    DOC (binary) không được python-docx hỗ trợ trực tiếp — nếu gặp DOC sẽ thử
    convert sang DOCX qua LibreOffice (nếu có), còn không thì raise UnsupportedDocumentError.
    """

    def supports(self, mime_type: str) -> bool:
        return mime_type in _WORD_MIMES

    async def extract(
        self,
        data: bytes,
        mime_type: str,
        *,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        return await asyncio.to_thread(self._extract_sync, data, mime_type, on_progress)

    def _extract_sync(
        self,
        data: bytes,
        mime_type: str,
        on_progress: ProgressCallback | None,
    ) -> OcrResult:
        import io

        try:
            import docx  # python-docx
        except ImportError as exc:
            raise UnsupportedDocumentError(
                "Thư viện python-docx chưa được cài đặt. Chạy: pip install python-docx"
            ) from exc

        # DOC (binary) — thử dùng LibreOffice convert sang DOCX trong memory
        if mime_type == "application/msword":
            data = self._convert_doc_to_docx(data)

        try:
            document = docx.Document(io.BytesIO(data))
        except Exception as exc:
            raise UnsupportedDocumentError(f"Không thể đọc tệp Word: {exc}") from exc

        paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]

        # Thêm nội dung từ các bảng
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)

        if on_progress is not None:
            try:
                on_progress(1, 1)
            except Exception:  # noqa: BLE001
                pass

        return OcrResult(
            page_count=1,
            blocks=[
                OcrBlock(page_number=1, paragraph_index=i, text=p, source="word")
                for i, p in enumerate(paragraphs)
            ],
            pages=[OcrPage(page_number=1, extraction="word")],
            engine="word",
        )

    def _convert_doc_to_docx(self, data: bytes) -> bytes:
        """Chuyển DOC sang DOCX bằng LibreOffice headless (nếu có)."""
        import shutil
        import subprocess
        import tempfile

        if not shutil.which("soffice"):
            raise UnsupportedDocumentError(
                "Định dạng DOC (cũ) yêu cầu LibreOffice để chuyển đổi. "
                "Vui lòng tải lên định dạng DOCX thay thế."
            )
        with tempfile.TemporaryDirectory() as tmpdir:
            import os

            src = os.path.join(tmpdir, "input.doc")
            with open(src, "wb") as f:
                f.write(data)
            subprocess.run(  # noqa: S603
                ["soffice", "--headless", "--convert-to", "docx", "--outdir", tmpdir, src],
                check=True,
                capture_output=True,
                timeout=60,
            )
            out = os.path.join(tmpdir, "input.docx")
            with open(out, "rb") as f:
                return f.read()


class CompositeOcrEngine:
    def __init__(self, engines: list[OcrEngine]):
        self._engines = engines

    def supports(self, mime_type: str) -> bool:
        return any(e.supports(_base_mime(mime_type)) for e in self._engines)

    async def extract(
        self,
        data: bytes,
        mime_type: str,
        *,
        on_progress: ProgressCallback | None = None,
    ) -> OcrResult:
        mime = _base_mime(mime_type)
        for e in self._engines:
            if e.supports(mime):
                return await e.extract(data, mime, on_progress=on_progress)
        raise UnsupportedDocumentError(f"Chưa hỗ trợ định dạng {mime_type}")


def _base_mime(mime_type: str) -> str:
    """'text/plain; charset=utf-8' -> 'text/plain'."""
    return (mime_type or "").split(";", 1)[0].strip().lower()


def get_ocr_engine(model: OcrModel | None = None, opts: OcrOptions | None = None) -> OcrEngine:
    """Engine tổng hợp theo cấu hình. `model` để tiêm model OCR khác (hoặc model giả trong test)."""
    s = get_settings()
    if model is None and s.env != "test":
        if s.ocr_engine == "rapid_vietocr":
            model = get_rapid_vietocr_model(
                vietocr_model=s.ocr_vietocr_model,
                device=s.ocr_device,
                remove_red_stamp=s.ocr_remove_red_stamp,
                lang=s.ocr_lang,
            )
    opts = opts or OcrOptions.from_settings()
    return CompositeOcrEngine([PdfEngine(model, opts), ImageEngine(model, opts), WordEngine(), PlainTextEngine()])
