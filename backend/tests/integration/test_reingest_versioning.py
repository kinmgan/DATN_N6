"""OCR lại (ingest force) tài liệu đã dùng: không được xóa chunk đã trích dẫn, và khối tổng quan phải thành "Đã cũ".

Mục 7.4 của đặc tả OCR Hub: chunk được phiên bản hóa (`superseded_at`), không xóa.
"""

from __future__ import annotations

import hashlib
import json

import pytest
from sqlalchemy import func, select

from app.core.enums import DocumentProcessingStatus
from app.modules.investigation.models import Citation, CitationReference, Evidence, InvestigationRun
from app.modules.investigation.tools.hybrid_search import keyword_fallback_search
from app.modules.knowledge.models import DocumentChunk
from app.modules.knowledge.services.content_service import ContentService
from app.modules.knowledge.services.ingestion_service import (
    IngestionService,
    legacy_ocr_raw_key,
    ocr_manifest_key,
    ocr_page_key,
    ocr_raw_key,
)
from app.modules.knowledge.services.knowledge_service import KnowledgeService
from app.modules.overview.services.overview_service import compute_workspace_fingerprint
from app.modules.workspace.models import SourceDocument, Workspace
from tests.fakes import FakeEmbedder, InMemoryStorage
from tests.unit.test_overview_service import _seed

pytestmark = pytest.mark.integration

TEXT = "Dieu 1. Ty le no tren von khong qua 3 lan.\n\nDieu 2. Tai san bao dam phai duoc dinh gia doc lap."


async def _ingested_content(session):
    storage, embedder = InMemoryStorage(), FakeEmbedder()
    content, _ = await ContentService(session, storage).store_file(TEXT.encode(), "text/plain", filename="bctc.txt")
    svc = IngestionService(session, storage=storage, embedder=embedder)
    await svc.ingest(content.content_id)
    await session.commit()
    return content, svc, storage


async def _cite_first_chunk(session, content_id):
    chunk = await session.scalar(select(DocumentChunk).where(DocumentChunk.content_id == content_id).limit(1))
    run = InvestigationRun()
    session.add(run)
    await session.flush()
    evidence = Evidence(run_id=run.run_id, extracted_content=chunk.chunk_text)
    session.add(evidence)
    await session.flush()
    citation = Citation(evidence_id=evidence.evidence_id, quote_snippet=chunk.chunk_text[:40])
    session.add(citation)
    await session.flush()
    session.add(CitationReference(citation_id=citation.citation_id, document_chunk_id=chunk.chunk_id))
    await session.commit()
    return chunk.chunk_id


async def test_force_reingest_keeps_cited_chunk(session):
    content, svc, _ = await _ingested_content(session)
    cited_chunk_id = await _cite_first_chunk(session, content.content_id)

    # Admin xử lý lại tài liệu (IngestDocumentPayload(force=True) -> ingest không skip)
    await svc.ingest(content.content_id)
    await session.commit()

    await session.refresh(content)
    assert content.status is DocumentProcessingStatus.INDEXED
    assert content.processing_version == 2
    # Chunk đã được trích dẫn vẫn còn (bị đánh dấu bản cũ), trích dẫn cũ vẫn mở được
    old = await session.get(DocumentChunk, cited_chunk_id)
    assert old is not None and old.superseded_at is not None and old.processing_version == 1
    ref = await session.scalar(select(CitationReference).where(CitationReference.document_chunk_id == cited_chunk_id))
    assert ref is not None


async def test_force_reingest_changes_workspace_fingerprint(session):
    env = await _seed(session, with_template=False)
    content, svc, _ = await _ingested_content(session)
    ws = await session.get(Workspace, env.ws_id)
    session.add(
        SourceDocument(
            application_id=ws.credit_application_id,
            workspace_id=env.ws_id,
            content_id=content.content_id,
            doc_title="bctc",
            source_url="dms://reingest-fp",
        )
    )
    await session.commit()
    before = await compute_workspace_fingerprint(session, env.ws_id)

    await svc.ingest(content.content_id)
    await session.commit()

    # Văn bản căn cứ đã được xử lý lại -> khối AI sinh trước đó phải bị coi là "Đã cũ"
    assert await compute_workspace_fingerprint(session, env.ws_id) != before


async def test_search_only_returns_current_chunks(session):
    content, svc, _ = await _ingested_content(session)
    n = await svc.chunks.count_for_content(content.content_id)
    await svc.ingest(content.content_id)
    await session.commit()

    total = await session.scalar(
        select(func.count()).select_from(DocumentChunk).where(DocumentChunk.content_id == content.content_id)
    )
    assert total == 2 * n  # bản cũ vẫn còn
    assert await svc.chunks.count_for_content(content.content_id) == n  # chỉ đếm bản hiện hành

    hits = await KnowledgeService(session, FakeEmbedder()).search(
        TEXT.replace("\n\n", "\n"), content_ids=[content.content_id], top_k=10
    )
    assert hits and all(h.chunk.superseded_at is None and h.chunk.processing_version == 2 for h in hits)

    kw = await keyword_fallback_search(
        session, query="Tai san bao dam", content_ids=[content.content_id], exclude_chunk_ids=set(), limit=10
    )
    assert kw and all(c.superseded_at is None for c in kw)


async def test_ocr_json_is_kept_per_run(session):
    content, svc, storage = await _ingested_content(session)
    await svc.ingest(content.content_id)
    await session.commit()

    for version in (1, 2):
        assert await storage.exists(ocr_manifest_key(content.content_id, version))
        assert await storage.exists(ocr_page_key(content.content_id, version, 1))
    assert (await svc.load_ocr_manifest(content.content_id))["processing_version"] == 2
    assert (await svc.load_ocr_manifest(content.content_id, 1))["processing_version"] == 1


async def test_ingest_writes_page_files_and_summary(session):
    content, svc, _ = await _ingested_content(session)
    await session.refresh(content)

    assert content.ocr_summary == {
        "confidence": None,
        "page_count": 1,
        "ocr_pages": 0,
        "rotated_pages": [],
        "review_pages": [],
    }
    manifest = await svc.load_ocr_manifest(content.content_id)
    assert manifest["schema_version"] == "1.1" and "blocks" not in manifest["pages"][0]
    page = await svc.load_ocr_page(content.content_id, 1)
    assert page["page_number"] == 1 and page["blocks"]
    assert await svc.load_ocr_page(content.content_id, 2) is None
    assert await svc.load_ocr_page(content.content_id, 0) is None


@pytest.mark.parametrize("key_of", [legacy_ocr_raw_key, lambda cid: ocr_raw_key(cid, 1)])
async def test_reads_single_file_json_from_older_runs(session, key_of):
    content, svc, storage = await _ingested_content(session)
    old = {
        "schema_version": "1.0",
        "page_count": 1,
        "pages": [{"page_number": 1, "extraction": "ocr", "blocks": [{"text": "cu"}]}],
    }
    storage.objects.clear()
    assert await svc.load_ocr_manifest(content.content_id) is None
    assert await svc.load_ocr_page(content.content_id, 1) is None

    await storage.put_object(key_of(content.content_id), json.dumps(old).encode(), "application/json")
    manifest = await svc.load_ocr_manifest(content.content_id)
    assert manifest["schema_version"] == "1.0" and "blocks" not in manifest["pages"][0]
    assert (await svc.load_ocr_page(content.content_id, 1))["blocks"] == [{"text": "cu"}]
    assert await svc.load_ocr_page(content.content_id, 2) is None


async def test_first_ingest_keeps_fingerprint_format(session):
    """Lần xử lý đầu không thêm hậu tố version: fingerprint lưu trước migration 0007 không bị coi là cũ."""
    env = await _seed(session, with_template=False)
    content, _, _ = await _ingested_content(session)
    ws = await session.get(Workspace, env.ws_id)
    doc = SourceDocument(
        application_id=ws.credit_application_id,
        workspace_id=env.ws_id,
        content_id=content.content_id,
        doc_title="bctc",
        source_url="dms://fp-format",
    )
    session.add(doc)
    await session.commit()
    expected = hashlib.sha256(f"{doc.doc_id}|{content.content_id}|INDEXED".encode()).hexdigest()
    assert await compute_workspace_fingerprint(session, env.ws_id) == expected
