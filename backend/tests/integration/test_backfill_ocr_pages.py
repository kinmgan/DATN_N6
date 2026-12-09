"""Kiểm thử script `scripts/backfill_ocr_pages.py` (OCR Hub Phase 3)."""

from __future__ import annotations

import hashlib
import json
import uuid

import pytest
from sqlalchemy import func, select

from app.core.enums import DocumentProcessingStatus
from app.infrastructure.document_processing.ocr import OcrBlock, OcrPage, OcrResult
from app.modules.knowledge.models import DocumentChunk, DocumentContent
from app.modules.knowledge.services.ingestion_service import ocr_manifest_key, ocr_page_key
from scripts.backfill_ocr_pages import _parse_args, backfill_ocr_pages
from tests.fakes import InMemoryStorage

pytestmark = pytest.mark.integration


class _FakeBackfillOcr:
    def __init__(self, text: str = "Doanh thu thuan 100 ty", *, confidence: float = 0.91):
        self.text = text
        self.confidence = confidence
        self.calls: list[str] = []

    async def extract(self, data: bytes, mime_type: str, on_progress=None) -> OcrResult:
        self.calls.append(mime_type)
        page = OcrPage(
            page_number=1,
            width=595.0,
            height=842.0,
            extraction="ocr",
            rotation_applied=90,
            confidence=self.confidence,
            kept_lines=2,
            dropped_lines=0,
            needs_review=self.confidence < 0.80,
            review_reasons=["LOW_CONFIDENCE"] if self.confidence < 0.80 else [],
        )
        block = OcrBlock(
            page_number=1,
            paragraph_index=0,
            text=self.text,
            bbox={"x0": 10.0, "y0": 20.0, "x1": 200.0, "y1": 40.0, "page_width": 595.0, "page_height": 842.0},
            confidence=self.confidence,
            source="ocr",
        )
        return OcrResult(page_count=1, blocks=[block], pages=[page], engine="fake-ocr")


async def _seed_content(
    session,
    storage: InMemoryStorage,
    *,
    mime_type: str = "application/pdf",
    status: DocumentProcessingStatus = DocumentProcessingStatus.INDEXED,
    processing_version: int = 1,
    raw_uri: str | None = None,
    chunk_text: str | None = "Doanh thu thuan 100 ty",
) -> DocumentContent:
    content_id = uuid.uuid4()
    payload = f"payload-{content_id}".encode()
    if raw_uri is None:
        raw_uri = await storage.put_object(f"raw/{content_id}.bin", payload, mime_type)

    content = DocumentContent(
        content_id=content_id,
        content_hash=hashlib.sha256(payload).hexdigest(),
        mime_type=mime_type,
        raw_storage_uri=raw_uri,
        file_size_bytes=len(payload),
        page_count=1,
        status=status,
        processing_version=processing_version,
        ocr_summary=None,
    )
    session.add(content)
    await session.flush()

    if chunk_text is not None:
        session.add(
            DocumentChunk(
                content_id=content_id,
                chunk_text=chunk_text,
                page_number=1,
                paragraph_index=0,
                embedding=[0.0] * 1024,
                embedding_model="fake",
                embedding_dim=1024,
                processing_version=max(1, processing_version),
            )
        )
    await session.commit()
    return content


async def test_backfill_dry_run_does_not_write(session):
    storage = InMemoryStorage()
    ocr = _FakeBackfillOcr()
    pdf = await _seed_content(session, storage, mime_type="application/pdf")

    report = await backfill_ocr_pages(session, storage=storage, ocr=ocr, dry_run=True)

    assert report.processed == 1
    assert report.skipped == 0
    assert report.failed == 0
    assert report.items[0].action == "would_process"
    assert ocr.calls == []
    assert not await storage.exists(ocr_manifest_key(pdf.content_id, 1))
    await session.refresh(pdf)
    assert pdf.ocr_summary is None


async def test_backfill_writes_pages_and_summary_without_touching_chunks(session):
    storage = InMemoryStorage()
    ocr = _FakeBackfillOcr(text="Doanh thu thuan 100 ty")
    pdf = await _seed_content(session, storage, mime_type="application/pdf", processing_version=2)
    chunks_before = await session.scalar(
        select(func.count()).select_from(DocumentChunk).where(DocumentChunk.content_id == pdf.content_id)
    )

    report = await backfill_ocr_pages(session, storage=storage, ocr=ocr, content_id=pdf.content_id)

    assert report.processed == 1
    assert report.failed == 0
    assert report.drift_warnings == 0

    await session.refresh(pdf)
    assert pdf.processing_version == 2
    assert pdf.status == DocumentProcessingStatus.INDEXED
    assert pdf.ocr_summary == {
        "confidence": 0.91,
        "page_count": 1,
        "ocr_pages": 1,
        "rotated_pages": [1],
        "review_pages": [],
    }

    manifest_raw = await storage.get_object(ocr_manifest_key(pdf.content_id, 2))
    manifest = json.loads(manifest_raw.decode("utf-8"))
    assert manifest["schema_version"] == "1.1"
    assert manifest["processing_version"] == 2
    assert await storage.exists(ocr_page_key(pdf.content_id, 2, 1))

    chunks_after = await session.scalar(
        select(func.count()).select_from(DocumentChunk).where(DocumentChunk.content_id == pdf.content_id)
    )
    assert chunks_after == chunks_before


async def test_backfill_skips_seed_word_text_and_existing_v11(session):
    storage = InMemoryStorage()
    ocr = _FakeBackfillOcr()

    await _seed_content(session, storage, raw_uri="s3://seed/demo.pdf")
    await _seed_content(
        session,
        storage,
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    await _seed_content(session, storage, mime_type="text/plain")
    await _seed_content(session, storage, status=DocumentProcessingStatus.PENDING)

    already = await _seed_content(session, storage, mime_type="application/pdf")
    await storage.put_object(
        ocr_manifest_key(already.content_id, 1),
        json.dumps({"schema_version": "1.1", "page_count": 1, "pages": []}).encode("utf-8"),
    )

    target = await _seed_content(session, storage, mime_type="image/png")

    report = await backfill_ocr_pages(session, storage=storage, ocr=ocr)

    assert report.processed == 1
    assert report.skipped == 4  # seed, docx, txt, already v1.1 (PENDING không nằm trong query INDEXED)
    assert ocr.calls == ["image/png"]
    assert await storage.exists(ocr_manifest_key(target.content_id, 1))


async def test_backfill_warns_on_char_drift_and_respects_limit(session):
    storage = InMemoryStorage()
    ocr = _FakeBackfillOcr(text="Noi dung hoan toan khac va dai hon rat nhieu so voi chunk cu")
    doc1 = await _seed_content(session, storage, chunk_text="Ngan")
    doc2 = await _seed_content(session, storage, chunk_text="Ngan")

    report = await backfill_ocr_pages(session, storage=storage, ocr=ocr, limit=1)

    assert report.processed == 1
    assert report.drift_warnings == 1
    assert report.items[0].drift_ratio is not None and report.items[0].drift_ratio > 0.05
    assert await storage.exists(ocr_manifest_key(doc1.content_id, 1))
    assert not await storage.exists(ocr_manifest_key(doc2.content_id, 1))


def test_parse_args_validation():
    cid = uuid.uuid4()
    args = _parse_args(["--content-id", str(cid), "--dry-run"])
    assert args.content_id == cid
    assert args.dry_run is True
    assert args.all is False

    args_all = _parse_args(["--all", "--limit", "5"])
    assert args_all.all is True
    assert args_all.limit == 5
