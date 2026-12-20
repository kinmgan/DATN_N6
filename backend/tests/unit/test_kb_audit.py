"""Unit tests cho phân hệ kiểm toán Kho tri thức (KB Audit — Phương án 1, 0 migration)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.dialects import postgresql

from app.core.enums import DocumentProcessingStatus
from app.core.exceptions import NotFoundError
from app.modules.audit.dtos.audit import KbAuditFilter
from app.modules.audit.repositories.knowledge_audit_repository import (
    KnowledgeAuditRepository,
    compute_effective_status,
)
from app.modules.audit.services.audit_service import AuditService


def _make_filter(**overrides) -> KbAuditFilter:
    defaults = dict(
        since=None,
        until=None,
        category_id=None,
        doc_id=None,
        q=None,
        effective_status=None,
        processing_status=None,
        cited_only=False,
        sort="desc",
        offset=0,
        limit=50,
    )
    defaults.update(overrides)
    return KbAuditFilter(**defaults)


def test_compute_effective_status_covers_all_states() -> None:
    today = date(2026, 12, 20)

    # Version cũ luôn là SUPERSEDED kể cả khi không đặt expiry_date
    assert (
        compute_effective_status(
            version_number=1,
            latest_version_number=2,
            effective_date=None,
            expiry_date=None,
            ref_date=today,
        )
        == "SUPERSEDED"
    )

    # Version mới nhất chưa tới ngày hiệu lực -> UPCOMING
    assert (
        compute_effective_status(
            version_number=2,
            latest_version_number=2,
            effective_date=today + timedelta(days=5),
            expiry_date=None,
            ref_date=today,
        )
        == "UPCOMING"
    )

    # Version mới nhất đã quá expiry_date -> EXPIRED
    assert (
        compute_effective_status(
            version_number=2,
            latest_version_number=2,
            effective_date=today - timedelta(days=30),
            expiry_date=today - timedelta(days=1),
            ref_date=today,
        )
        == "EXPIRED"
    )

    # Version mới nhất trong khoảng hiệu lực -> ACTIVE
    assert (
        compute_effective_status(
            version_number=2,
            latest_version_number=2,
            effective_date=today - timedelta(days=10),
            expiry_date=today + timedelta(days=10),
            ref_date=today,
        )
        == "ACTIVE"
    )


def test_knowledge_audit_repository_query_compiles_with_all_filters() -> None:
    repo = KnowledgeAuditRepository(session=SimpleNamespace())  # type: ignore[arg-type]
    f = _make_filter(
        q="TT39",
        effective_status="SUPERSEDED",
        processing_status="INDEXED",
        cited_only=True,
    )
    stmt = repo._build_filtered_query(f)
    sql = str(
        stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
    ).lower()

    assert "max(knowledge_document_versions.version_number)" in sql
    assert "citation_references" in sql
    assert "document_chunks" in sql
    assert "superseded" in sql


async def test_audit_service_kb_detail_and_exports() -> None:
    now = datetime.now(UTC)
    ver_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    content_id = uuid.uuid4()
    cat_id = uuid.uuid4()

    row = SimpleNamespace(
        version_id=ver_id,
        doc_id=doc_id,
        content_id=content_id,
        category_id=cat_id,
        category_title="Chính sách nội bộ",
        version_number=2,
        latest_version_number=2,
        title="P01 DemoBank Credit Policy v2",
        effective_date=date(2026, 1, 1),
        expiry_date=None,
        effective_status="ACTIVE",
        processing_status=DocumentProcessingStatus.INDEXED,
        content_hash="a" * 64,
        mime_type="text/markdown",
        file_size_bytes=12_345,
        page_count=12,
        updated_at=now,
        updated_by_id=uuid.uuid4(),
        updated_by_username="admin_kb",
        citation_count=1,
        last_cited_at=now,
    )
    cit_row = SimpleNamespace(
        citation_id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        turn_id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        application_id=uuid.uuid4(),
        company_name="Công ty CP Đông Hải Bến Tre",
        tax_code="1300358260",
        user_query="Kiểm tra D/E theo P01",
        quote_snippet="D/E nhóm Sản xuất <= 2.5 (HARD)",
        page_number=4,
        cited_at=now,
    )

    svc = AuditService(session=SimpleNamespace())  # type: ignore[arg-type]
    svc._kb_repo.get_version_row = AsyncMock(return_value=row)  # type: ignore[method-assign]
    svc._kb_repo.list_citations_for_content = AsyncMock(return_value=[cit_row])  # type: ignore[method-assign]
    svc._kb_repo.list_versions = AsyncMock(return_value=[row])  # type: ignore[method-assign]
    svc._kb_repo.count_versions = AsyncMock(return_value=1)  # type: ignore[method-assign]

    list_res = await svc.list_kb_versions(_make_filter())
    assert list_res.total == 1
    assert list_res.items[0].is_latest is True
    assert list_res.items[0].citation_count == 1
    assert list_res.items[0].updated_by is not None
    assert list_res.items[0].updated_by.username == "admin_kb"

    detail = await svc.get_kb_version_detail(ver_id)
    assert detail.version_id == ver_id
    assert detail.updated_by is not None and detail.updated_by.username == "admin_kb"
    assert len(detail.citations) == 1
    assert detail.citations[0].company_name == "Công ty CP Đông Hải Bến Tre"

    # CSV export
    csv_chunks = [c async for c in svc.export_kb_csv(_make_filter())]
    csv_text = "".join(csv_chunks)
    assert "P01 DemoBank Credit Policy v2" in csv_text
    assert "admin_kb" in csv_text
    assert "ACTIVE" in csv_text

    # XLSX export (valid zip header PK)
    xlsx_bytes = await svc.export_kb_xlsx(_make_filter())
    assert xlsx_bytes[:2] == b"PK"

    # Missing version raises NotFoundError
    svc._kb_repo.get_version_row = AsyncMock(return_value=None)  # type: ignore[method-assign]
    with pytest.raises(NotFoundError):
        await svc.get_kb_version_detail(uuid.uuid4())
