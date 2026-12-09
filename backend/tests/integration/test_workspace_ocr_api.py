"""API đọc kết quả OCR cho chuyên viên (OCR Hub phase 4)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import date

import httpx
import pymupdf
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import DocumentProcessingStatus
from app.infrastructure.document_processing.layout import TextLine
from app.infrastructure.document_processing.ocr import OcrOptions, PdfEngine
from app.modules.knowledge.models import (
    DocumentContent,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.knowledge.services.ingestion_service import IngestionService, legacy_ocr_raw_key
from app.modules.workspace.models import SourceDocument
from tests.fakes import FakeEmbedder, InMemoryStorage
from tests.integration.test_w9_analyst_api import (  # noqa: F401 - `client` là fixture
    _login,
    _seed_two_workspaces,
    client,
)

pytestmark = pytest.mark.integration


class _TableScanModel:
    name = "fake-scan"

    def recognize(self, image):
        rows = [("Chi tieu", "Nam 2025"), ("Doanh thu", "410"), ("Loi nhuan", "28")]
        lines = []
        for i, (left, right) in enumerate(rows):
            y = 200 + i * 40
            lines += [TextLine(left, (100, y, 300, y + 25), 0.7), TextLine(right, (700, y, 850, y + 25), 0.7)]
        return lines


def _content(seed: str, mime: str = "application/pdf", **extra) -> DocumentContent:
    return DocumentContent(
        content_hash=hashlib.sha256(seed.encode()).hexdigest(),
        mime_type=mime,
        raw_storage_uri=f"s3://seed/{seed}",
        file_size_bytes=100,
        status=DocumentProcessingStatus.INDEXED,
        **extra,
    )


def _source_doc(ws, content: DocumentContent) -> SourceDocument:
    return SourceDocument(
        application_id=ws.credit_application_id,
        workspace_id=ws.workspace_id,
        content_id=content.content_id,
        doc_title="tai lieu",
        source_url=f"dms://{uuid.uuid4()}",
    )


async def test_ocr_page_api_returns_page_summary_and_enforces_access(
    client: httpx.AsyncClient,  # noqa: F811
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    env = await _seed_two_workspaces(session)
    h_a1 = await _login(client, env.a1.username)
    h_a2 = await _login(client, env.a2.username)
    storage = InMemoryStorage()
    monkeypatch.setattr("app.modules.workspace.services.workspace_service.get_storage", lambda: storage)

    blank = pymupdf.open()  # trang không có text layer -> chạy OCR
    blank.new_page()
    blank.new_page()
    scanned = _content("scan")
    scanned.raw_storage_uri = await storage.put_object("raw/scan.pdf", blank.tobytes(), "application/pdf")
    legacy = _content("legacy", "image/png", page_count=1, processing_version=1)
    no_json = _content("no-json", "text/plain")
    policy = _content("policy")
    foreign = _content("foreign")
    session.add_all([scanned, legacy, no_json, policy, foreign])
    await session.flush()
    category = KnowledgeCategory(title="Quy dinh")
    session.add(category)
    await session.flush()
    kn_doc = KnowledgeDocument(knowledge_category_id=category.knowledge_category_id)
    session.add(kn_doc)
    await session.flush()
    session.add_all(
        [
            _source_doc(env.ws_1, scanned),
            _source_doc(env.ws_1, legacy),
            _source_doc(env.ws_1, no_json),
            _source_doc(env.ws_2, foreign),
            KnowledgeDocumentVersion(
                knowledge_document_id=kn_doc.doc_id,
                content_id=policy.content_id,
                version_number=1,
                title="Quy che cho vay",
                effective_date=date(2025, 1, 1),
            ),
        ]
    )
    ingestion = IngestionService(
        session, storage=storage, ocr=PdfEngine(_TableScanModel(), OcrOptions()), embedder=FakeEmbedder()
    )
    await ingestion.ingest(scanned.content_id)
    await storage.put_object(
        legacy_ocr_raw_key(legacy.content_id),
        b'{"schema_version": "1.0", "page_count": 1, "pages": [{"page_number": 1, "extraction": "ocr",'
        b' "blocks": [{"block_id": "p1-b0", "type": "text", "paragraph_index": 0, "source": "ocr",'
        b' "text": "cu"}]}]}',
        "application/json",
    )
    await session.commit()

    base = f"/api/v1/workspaces/{env.ws_1.workspace_id}/documents"

    def url(content: DocumentContent) -> str:
        return f"{base}/{content.content_id}/ocr"

    listing = (await client.get(base, headers=h_a1)).json()
    by_content = {d["content_id"]: d for d in listing["workspace_documents"] + listing["knowledge_documents"]}
    summary = by_content[str(scanned.content_id)]["ocr_summary"]
    assert (summary["page_count"], summary["ocr_pages"], summary["review_pages"]) == (2, 2, [1, 2])
    assert summary["confidence"] == pytest.approx(0.7)
    assert by_content[str(legacy.content_id)]["ocr_summary"] is None
    assert str(policy.content_id) in by_content

    body = (await client.get(url(scanned), params={"page": 2}, headers=h_a1)).json()
    assert body["available"] and body["media_kind"] == "pdf" and body["schema_version"] == "1.1"
    assert body["page_count"] == 2 and body["page"]["page_number"] == 2 and body["page"]["blocks"]
    assert body["review_confidence_threshold"] == 0.8
    assert body["ocr_summary"]["review_pages"] == [1, 2]
    assert body["page"]["review_reasons"] == ["LOW_CONFIDENCE"]
    table = next(b for b in body["page"]["blocks"] if b["type"] == "table")
    assert (table["table"]["n_rows"], table["table"]["n_cols"]) == (3, 2)
    assert len(table["bbox_norm"]) == 4 and table["table"]["cells"][0]["text"] == "Chi tieu"
    assert (await client.get(url(scanned), params={"page": 3}, headers=h_a1)).status_code == 404
    assert (await client.get(url(scanned), params={"page": 0}, headers=h_a1)).status_code == 422

    old = (await client.get(url(legacy), headers=h_a1)).json()
    assert old["available"] and old["media_kind"] == "image" and old["schema_version"] == "1.0"
    assert old["page"]["needs_review"] is None and old["page"]["rotation_applied"] is None

    empty = (await client.get(url(no_json), headers=h_a1)).json()
    assert (empty["available"], empty["media_kind"], empty["page"]) == (False, "other", None)

    assert (await client.get(url(policy), headers=h_a1)).status_code == 200
    assert (await client.get(url(foreign), headers=h_a1)).status_code == 403
    assert (await client.get(url(scanned), headers=h_a2)).status_code == 403
