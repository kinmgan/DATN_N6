"""OCR / trích xuất văn bản.

Mặc định: PDF có text layer (PyMuPDF, giữ trang + bounding box) và text/plain.
PDF scan / ảnh: cắm engine OCR (Tesseract, PaddleOCR, VLM...) bằng cách viết một `OcrEngine`
mới và đăng ký trong `get_ocr_engine()`.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Protocol

from app.core.exceptions import UnsupportedDocumentError


@dataclass(slots=True)
class OcrBlock:
    page_number: int  # bắt đầu từ 1
    paragraph_index: int  # thứ tự khối trong trang, bắt đầu từ 0
    text: str
    bbox: dict | None = None  # {"x0","y0","x1","y1","page_width","page_height"}


@dataclass(slots=True)
class OcrResult:
    page_count: int
    blocks: list[OcrBlock] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n\n".join(b.text for b in self.blocks)


class OcrEngine(Protocol):
    def supports(self, mime_type: str) -> bool: ...
    async def extract(self, data: bytes, mime_type: str) -> OcrResult: ...


class PdfTextEngine:
    """PDF có text layer. PDF scan (không có text) -> báo lỗi rõ ràng để cắm OCR ảnh."""

    def supports(self, mime_type: str) -> bool:
        return mime_type == "application/pdf"

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        return await asyncio.to_thread(self._extract_sync, data)

    @staticmethod
    def _extract_sync(data: bytes) -> OcrResult:
        import fitz  # PyMuPDF

        blocks: list[OcrBlock] = []
        with fitz.open(stream=data, filetype="pdf") as doc:
            for page in doc:
                w, h = page.rect.width, page.rect.height
                idx = 0
                for x0, y0, x1, y1, text, _no, btype in page.get_text("blocks"):
                    text = (text or "").strip()
                    if btype != 0 or not text:
                        continue
                    blocks.append(
                        OcrBlock(
                            page_number=page.number + 1,
                            paragraph_index=idx,
                            text=text,
                            bbox={"x0": x0, "y0": y0, "x1": x1, "y1": y1, "page_width": w, "page_height": h},
                        )
                    )
                    idx += 1
            pages = doc.page_count
        if pages and not blocks:
            raise UnsupportedDocumentError(
                "PDF không có text layer (scan). Cần cắm OCR engine ảnh trong ocr.get_ocr_engine()."
            )
        return OcrResult(page_count=pages, blocks=blocks)


class PlainTextEngine:
    def supports(self, mime_type: str) -> bool:
        return mime_type.startswith("text/")

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        text = data.decode("utf-8", errors="replace")
        paras = [p.strip() for p in text.split("\n\n") if p.strip()]
        return OcrResult(
            page_count=1,
            blocks=[OcrBlock(page_number=1, paragraph_index=i, text=p) for i, p in enumerate(paras)],
        )


class CompositeOcrEngine:
    def __init__(self, engines: list[OcrEngine]):
        self._engines = engines

    def supports(self, mime_type: str) -> bool:
        return any(e.supports(mime_type) for e in self._engines)

    async def extract(self, data: bytes, mime_type: str) -> OcrResult:
        for e in self._engines:
            if e.supports(mime_type):
                return await e.extract(data, mime_type)
        raise UnsupportedDocumentError(f"Chưa hỗ trợ định dạng {mime_type}")


def get_ocr_engine() -> OcrEngine:
    # TODO(ban): thêm engine OCR ảnh/scan vào danh sách này.
    return CompositeOcrEngine([PdfTextEngine(), PlainTextEngine()])
