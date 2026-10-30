"""Pipeline ingest (OCR -> chunk -> embed) + tìm kiếm vector với fake embedder/storage."""

import pytest

from app.core.enums import DocumentProcessingStatus
from app.modules.knowledge.services.content_service import ContentService
from app.modules.knowledge.services.ingestion_service import IngestionService
from app.modules.knowledge.services.knowledge_service import KnowledgeService
from tests.fakes import FakeEmbedder, InMemoryStorage

pytestmark = pytest.mark.integration

TEXT = "Dieu 1. Ty le no tren von khong qua 3 lan.\n\nDieu 2. Tai san bao dam phai duoc dinh gia doc lap."


async def test_ingest_then_semantic_search(session):
    storage, embedder = InMemoryStorage(), FakeEmbedder()
    content, created = await ContentService(session, storage).store_file(TEXT.encode(), "text/plain", filename="qd.txt")
    assert created
    _, created_again = await ContentService(session, storage).store_file(TEXT.encode(), "text/plain")
    assert not created_again  # dedupe theo SHA-256

    n = await IngestionService(session, storage=storage, embedder=embedder).ingest(content.content_id)
    assert n >= 1
    await session.refresh(content)
    assert content.status is DocumentProcessingStatus.INDEXED
    assert content.text_ocr_uri and content.page_count == 1

    # Idempotent: ingest lại không nhân đôi chunk
    assert await IngestionService(session, storage=storage, embedder=embedder).ingest(content.content_id) == n

    # Văn bản nhỏ -> 1 chunk, các đoạn nối bằng "\n" (xem chunker)
    assert n == 1
    hits = await KnowledgeService(session, embedder).search(
        TEXT.replace("\n\n", "\n"), content_ids=[content.content_id], top_k=3
    )
    assert hits and hits[0].distance < 0.01  # cùng nội dung -> khoảng cách ~0
    assert hits[0].chunk.page_number == 1
