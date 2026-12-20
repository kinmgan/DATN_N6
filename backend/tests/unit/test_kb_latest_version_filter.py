"""Unit tests đảm bảo các truy vấn KB của Agent và User Portal chỉ lấy phiên bản mới nhất còn hiệu lực,
không lọt version cũ (vẫn giữ nguyên version cũ trong DB để phục vụ audit và trích dẫn lịch sử).
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace

from sqlalchemy.dialects import postgresql

from app.modules.investigation.tools.hybrid_search import resolve_knowledge_content_meta_map
from app.modules.investigation.tools.list_documents import ListDocumentsTool
from app.modules.workspace.services.workspace_service import WorkspaceService


class _CapturingSession:
    """Fake AsyncSession ghi lại toàn bộ SQLAlchemy statement được thực thi."""

    def __init__(self) -> None:
        self.statements: list[object] = []

    async def execute(self, stmt):
        self.statements.append(stmt)
        return SimpleNamespace(all=lambda: [], first=lambda: None)


def _compile_sql(stmt: object) -> str:
    return str(stmt.compile(dialect=postgresql.dialect())).lower()


def _assert_latest_active_version_sql(sql: str) -> None:
    assert "max(knowledge_document_versions.version_number)" in sql
    assert "group by knowledge_document_versions.knowledge_document_id" in sql
    assert "knowledge_document_versions.version_number =" in sql
    assert "knowledge_document_versions.effective_date" in sql
    assert "knowledge_document_versions.expiry_date" in sql


async def test_resolve_knowledge_content_meta_map_filters_latest_version_only() -> None:
    """`search_knowledge` / `resolve_knowledge_content_meta_map` chỉ lấy max(version_number) còn hiệu lực."""
    session = _CapturingSession()
    await resolve_knowledge_content_meta_map(session)

    assert len(session.statements) == 1
    _assert_latest_active_version_sql(_compile_sql(session.statements[0]))


async def test_list_documents_tool_filters_latest_kb_version_only() -> None:
    """`list_documents` (scope='knowledge') chỉ liệt kê max(version_number) còn hiệu lực."""
    session = _CapturingSession()

    @asynccontextmanager
    async def _factory():
        yield session

    tool = ListDocumentsTool(workspace_id=uuid.uuid4(), session_factory=_factory)
    result = await tool.run(scope="knowledge")

    assert not result.is_error
    assert len(session.statements) == 1
    _assert_latest_active_version_sql(_compile_sql(session.statements[0]))


async def test_list_workspace_documents_filters_latest_kb_version_only() -> None:
    """`WorkspaceService.list_workspace_documents` chỉ trả về max(version_number) còn hiệu lực cho KB."""
    session = _CapturingSession()
    svc = WorkspaceService(session)
    workspace = SimpleNamespace(workspace_id=uuid.uuid4())

    await svc.list_workspace_documents(workspace)

    # Statement 0: workspace SourceDocument, Statement 1: KnowledgeDocumentVersion
    assert len(session.statements) == 2
    _assert_latest_active_version_sql(_compile_sql(session.statements[1]))


async def test_verify_accessible_document_allows_historical_kb_version_for_audit() -> None:
    """`verify_accessible_document` vẫn cho phép mở content_id của version cũ khi đối chiếu citation/audit."""
    session = _CapturingSession()
    svc = WorkspaceService(session)

    try:
        await svc.verify_accessible_document(uuid.uuid4(), uuid.uuid4())
    except Exception:
        # Không tìm thấy row trong fake session -> ForbiddenError là kỳ vọng
        pass

    assert len(session.statements) == 2
    kn_sql = _compile_sql(session.statements[1])
    assert "knowledge_document_versions.content_id =" in kn_sql
    assert "max(knowledge_document_versions.version_number)" not in kn_sql
