import fitz  # PyMuPDF
import pytest

from app.core.exceptions import UnsupportedDocumentError
from app.infrastructure.document_processing.chunker import chunk_blocks
from app.infrastructure.document_processing.ocr import OcrBlock, get_ocr_engine


def _block(page, idx, text):
    return OcrBlock(page_number=page, paragraph_index=idx, text=text, bbox={"x0": 0, "y0": 0, "x1": 1, "y1": 1})


def test_chunker_groups_within_page_and_keeps_provenance():
    blocks = [_block(1, 0, "a" * 50), _block(1, 1, "b" * 50), _block(2, 0, "c" * 50)]
    chunks = chunk_blocks(blocks, max_chars=200, overlap_chars=20)
    assert [c.page_number for c in chunks] == [1, 2]  # không gộp qua trang
    assert chunks[0].paragraph_index == 0 and len(chunks[0].bounding_boxes) == 2


def test_chunker_splits_long_block_with_overlap():
    chunks = chunk_blocks([_block(3, 7, "x" * 1000)], max_chars=400, overlap_chars=100)
    assert len(chunks) == 4 and all(len(c.text) <= 400 for c in chunks)
    assert all(c.page_number == 3 and c.paragraph_index == 7 for c in chunks)


async def test_pdf_text_extraction_keeps_pages_and_boxes():
    doc = fitz.open()
    for t in ("Doanh thu 410 ty dong", "Loi nhuan 28 ty dong"):
        doc.new_page().insert_text((72, 72), t)
    result = await get_ocr_engine().extract(doc.tobytes(), "application/pdf")
    assert result.page_count == 2
    assert [b.page_number for b in result.blocks] == [1, 2]
    assert result.blocks[0].bbox["page_width"] > 0


async def test_pdf_without_text_layer_raises_clear_error():
    doc = fitz.open()
    doc.new_page()
    with pytest.raises(UnsupportedDocumentError):
        await get_ocr_engine().extract(doc.tobytes(), "application/pdf")


async def test_unsupported_mime():
    with pytest.raises(UnsupportedDocumentError):
        await get_ocr_engine().extract(b"x", "application/zip")
