"""TC_KB_013: ImageEngine phải hỗ trợ image/webp (chuyển sang PNG trước khi mở bằng pymupdf)."""

from __future__ import annotations

import io

from PIL import Image

from app.infrastructure.document_processing.ocr import IMAGE_MIME_TYPES, ImageEngine


def test_webp_is_supported():
    assert "image/webp" in IMAGE_MIME_TYPES
    assert ImageEngine().supports("image/webp")


def test_webp_bytes_open_via_png_conversion():
    import pymupdf

    buf = io.BytesIO()
    Image.new("RGB", (32, 32), "white").save(buf, format="WEBP")
    with Image.open(io.BytesIO(buf.getvalue())) as im:
        out = io.BytesIO()
        im.convert("RGB").save(out, format="PNG")
    doc = pymupdf.open(stream=out.getvalue(), filetype=IMAGE_MIME_TYPES["image/webp"])
    assert doc.page_count == 1
