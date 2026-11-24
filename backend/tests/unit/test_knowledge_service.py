"""Unit test phân hệ Kho tri thức (W8): ràng buộc nghiệp vụ của KnowledgeService và phân quyền API.

Không cần Postgres/Redis/MinIO: repository và ContentService được thay bằng AsyncMock.
"""

from __future__ import annotations

import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.core.enums import DocumentProcessingStatus, UserRole
from app.core.exceptions import BadRequestError, ConflictError, UnsupportedDocumentError
from app.modules.knowledge.services.knowledge_service import (
    MAX_UPLOAD_BYTES,
    KnowledgeService,
    _normalize_mime_type,
)

PDF = b"%PDF-1.4 fake"


def _content(status: DocumentProcessingStatus = DocumentProcessingStatus.PENDING) -> SimpleNamespace:
    return SimpleNamespace(content_id=uuid.uuid4(), status=status)


async def _set_attrs(obj, **values):
    for k, v in values.items():
        setattr(obj, k, v)
    return obj


@pytest.fixture
def svc() -> KnowledgeService:
    s = KnowledgeService(MagicMock(), embedder=AsyncMock(), storage=MagicMock())
    s.categories = AsyncMock()
    s.documents = AsyncMock()
    s.versions = AsyncMock()
    s.chunks = AsyncMock()
    s.content_service = MagicMock()
    s.content_service.store_file = AsyncMock()
    s.content_service.enqueue_ingest = AsyncMock()
    s.content_service.contents = MagicMock()
    s.content_service.contents.update = AsyncMock(side_effect=_set_attrs)
    s.documents.create.return_value = SimpleNamespace(doc_id=uuid.uuid4())
    s.versions.create.side_effect = lambda **kw: SimpleNamespace(version_id=uuid.uuid4(), **kw)
    return s


# ── Danh mục ──────────────────────────────────────────────────────────────────


async def test_create_category_rejects_duplicate_title(svc):
    svc.categories.get_by_title.return_value = SimpleNamespace(knowledge_category_id=uuid.uuid4())
    with pytest.raises(ConflictError):
        await svc.create_category("  Quy định nội bộ ")
    svc.categories.get_by_title.assert_awaited_with("Quy định nội bộ")


async def test_create_category_rejects_blank_title(svc):
    with pytest.raises(BadRequestError):
        await svc.create_category("   ")


async def test_update_category_allows_keeping_own_title(svc):
    cat_id = uuid.uuid4()
    svc.categories.get_by_title.return_value = SimpleNamespace(knowledge_category_id=cat_id)
    await svc.update_category(cat_id, "Pháp luật")
    svc.categories.update.assert_awaited_once()


async def test_delete_category_with_documents_is_blocked(svc):
    svc.categories.count_documents.return_value = 3
    with pytest.raises(ConflictError):
        await svc.delete_category(uuid.uuid4())
    svc.categories.delete.assert_not_awaited()


async def test_delete_empty_category(svc):
    svc.categories.count_documents.return_value = 0
    await svc.delete_category(uuid.uuid4())
    svc.categories.delete.assert_awaited_once()


# ── Upload tài liệu ───────────────────────────────────────────────────────────


def test_normalize_mime_type():
    assert _normalize_mime_type("application/octet-stream", "QD-01.PDF") == "application/pdf"
    assert _normalize_mime_type(None, "scan.jpg") == "image/jpeg"
    assert _normalize_mime_type("text/plain; charset=utf-8", "a.txt") == "text/plain"
    with pytest.raises(UnsupportedDocumentError):
        _normalize_mime_type("application/zip", "a.zip")


@pytest.mark.parametrize(
    ("kwargs", "exc"),
    [
        ({"data": b""}, BadRequestError),
        ({"data": b"x" * (MAX_UPLOAD_BYTES + 1)}, BadRequestError),
        ({"mime_type": "application/zip", "filename": "a.zip"}, UnsupportedDocumentError),
        ({"title": "   "}, BadRequestError),
        ({"effective_date": date(2026, 1, 10), "expiry_date": date(2026, 1, 1)}, BadRequestError),
    ],
)
async def test_create_document_validations(svc, kwargs, exc):
    params = {
        "knowledge_category_id": uuid.uuid4(),
        "title": "Quy định cho vay",
        "data": PDF,
        "mime_type": "application/pdf",
        "filename": "qd.pdf",
    } | kwargs
    with pytest.raises(exc):
        await svc.create_document_with_upload(**params)
    svc.content_service.store_file.assert_not_awaited()


async def test_create_document_new_content_is_ingested_after_dispatch(svc):
    content = _content()
    svc.content_service.store_file.return_value = (content, True)
    _doc, ver, _c, created = await svc.create_document_with_upload(
        knowledge_category_id=uuid.uuid4(),
        title=" Quy định cho vay ",
        data=PDF,
        mime_type="application/pdf",
        filename="qd.pdf",
    )
    assert created and ver.version_number == 1 and ver.title == "Quy định cho vay"
    svc.content_service.enqueue_ingest.assert_not_awaited()  # chỉ đẩy sau khi controller commit

    await svc.dispatch_pending_ingests()
    svc.content_service.enqueue_ingest.assert_awaited_once_with(content.content_id, force=False)
    await svc.dispatch_pending_ingests()  # đã xả hàng đợi -> không đẩy lại
    assert svc.content_service.enqueue_ingest.await_count == 1


async def test_duplicate_failed_content_is_retried(svc):
    content = _content(DocumentProcessingStatus.FAILED)
    svc.content_service.store_file.return_value = (content, False)
    await svc.create_document_with_upload(
        knowledge_category_id=uuid.uuid4(), title="QĐ", data=PDF, mime_type="application/pdf", filename="a.pdf"
    )
    assert content.status == DocumentProcessingStatus.PENDING
    await svc.dispatch_pending_ingests()
    svc.content_service.enqueue_ingest.assert_awaited_once_with(content.content_id, force=True)


async def test_duplicate_indexed_content_is_not_reingested(svc):
    svc.content_service.store_file.return_value = (_content(DocumentProcessingStatus.INDEXED), False)
    await svc.create_document_with_upload(
        knowledge_category_id=uuid.uuid4(), title="QĐ", data=PDF, mime_type="application/pdf", filename="a.pdf"
    )
    await svc.dispatch_pending_ingests()
    svc.content_service.enqueue_ingest.assert_not_awaited()


# ── Phiên bản ─────────────────────────────────────────────────────────────────


async def test_upload_new_version_locks_document_and_increments_number(svc):
    doc_id = uuid.uuid4()
    svc.content_service.store_file.return_value = (_content(), True)
    svc.versions.next_version_number.return_value = 3
    ver, _content_obj, _created = await svc.upload_new_version(
        doc_id, title="QĐ sửa đổi", data=PDF, mime_type="application/pdf", filename="v3.pdf"
    )
    svc.documents.get_for_update.assert_awaited_once_with(doc_id)
    assert ver.version_number == 3 and ver.knowledge_document_id == doc_id


async def test_delete_only_version_is_blocked(svc):
    svc.versions.get_or_raise.return_value = SimpleNamespace(knowledge_document_id=uuid.uuid4())
    svc.versions.count_by_doc.return_value = 1
    with pytest.raises(ConflictError):
        await svc.delete_version(uuid.uuid4())
    svc.versions.delete.assert_not_awaited()


async def test_delete_version_when_multiple(svc):
    svc.versions.get_or_raise.return_value = SimpleNamespace(knowledge_document_id=uuid.uuid4())
    svc.versions.count_by_doc.return_value = 2
    await svc.delete_version(uuid.uuid4())
    svc.versions.delete.assert_awaited_once()


async def test_update_version_validates_merged_date_range(svc):
    ver = SimpleNamespace(effective_date=date(2026, 1, 10), expiry_date=None)
    svc.versions.get_with_content.return_value = (ver, _content())
    with pytest.raises(BadRequestError):
        await svc.update_version(uuid.uuid4(), expiry_date=date(2026, 1, 1), fields_set={"expiry_date"})


async def test_retry_ingest_rejects_indexed_version(svc):
    svc.versions.get_with_content.return_value = (SimpleNamespace(), _content(DocumentProcessingStatus.INDEXED))
    with pytest.raises(ConflictError):
        await svc.prepare_retry_ingest(uuid.uuid4())


async def test_retry_ingest_resets_failed_version(svc):
    content = _content(DocumentProcessingStatus.FAILED)
    svc.versions.get_with_content.return_value = (SimpleNamespace(), content)
    await svc.prepare_retry_ingest(uuid.uuid4())
    assert content.status == DocumentProcessingStatus.PENDING
    await svc.dispatch_pending_ingests()
    svc.content_service.enqueue_ingest.assert_awaited_once_with(content.content_id, force=True)


# ── Tìm kiếm ──────────────────────────────────────────────────────────────────


async def test_search_active_only_without_active_versions_skips_embedding(svc):
    svc.versions.list_active_content_ids.return_value = []
    assert await svc.search_knowledge("lãi suất cho vay", active_only=True) == []
    svc._embedder.embed.assert_not_awaited()


async def test_search_blank_query_returns_empty(svc):
    assert await svc.search_knowledge("   ") == []


# ── Controller: đọc file giới hạn & phân quyền ────────────────────────────────


class _FakeUpload:
    def __init__(self, data: bytes):
        self._data, self._pos = data, 0

    async def read(self, size: int = -1) -> bytes:
        end = len(self._data) if size < 0 else self._pos + size
        chunk, self._pos = self._data[self._pos : end], min(end, len(self._data))
        return chunk


async def test_read_upload_limited():
    from app.modules.knowledge.controllers.knowledge_controller import _read_upload_limited

    assert await _read_upload_limited(_FakeUpload(b"abc" * 1000), max_bytes=5000) == b"abc" * 1000
    with pytest.raises(BadRequestError):
        await _read_upload_limited(_FakeUpload(b"x" * 5001), max_bytes=5000)


@pytest.fixture
def analyst_client():
    from fastapi import FastAPI

    from app.api.deps import get_current_user
    from app.core.config import get_settings
    from app.core.exceptions import install_exception_handlers
    from app.infrastructure.database import get_session
    from app.modules.knowledge.controllers.knowledge_controller import router as knowledge_router

    app = FastAPI()
    install_exception_handlers(app)
    prefix = get_settings().api_prefix
    app.include_router(knowledge_router, prefix=prefix)

    async def _session():
        yield MagicMock()

    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role=UserRole.ANALYST)
    app.dependency_overrides[get_session] = _session
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test"), prefix


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("POST", "/knowledge/categories", {"json": {"title": "X"}}),
        ("PATCH", f"/knowledge/categories/{uuid.uuid4()}", {"json": {"title": "X"}}),
        ("DELETE", f"/knowledge/categories/{uuid.uuid4()}", {}),
        ("PATCH", f"/knowledge/documents/{uuid.uuid4()}", {"json": {"knowledge_category_id": str(uuid.uuid4())}}),
        ("DELETE", f"/knowledge/documents/{uuid.uuid4()}", {}),
        ("PATCH", f"/knowledge/versions/{uuid.uuid4()}", {"json": {"title": "X"}}),
        ("DELETE", f"/knowledge/versions/{uuid.uuid4()}", {}),
        ("POST", f"/knowledge/versions/{uuid.uuid4()}/retry-ingest", {}),
        (
            "POST",
            "/knowledge/documents",
            {
                "data": {"knowledge_category_id": str(uuid.uuid4()), "title": "X"},
                "files": {"file": ("a.pdf", PDF, "application/pdf")},
            },
        ),
    ],
)
async def test_write_endpoints_require_admin(analyst_client, method, path, kwargs):
    client, prefix = analyst_client
    async with client:
        resp = await client.request(method, prefix + path, **kwargs)
    assert resp.status_code == 403, resp.text
