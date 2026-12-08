"""Test Phase 7: fingerprint workspace và cờ is_stale."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.enums import DocumentProcessingStatus
from app.modules.knowledge.models import DocumentContent
from app.modules.overview.models import WorkspaceOverviewSection
from app.modules.overview.services.overview_service import (
    OverviewService,
    compute_workspace_fingerprint,
    run_generation,
)
from app.modules.workspace.models import SourceDocument, Workspace
from tests.unit.test_overview_service import FakeConversation, _seed

integ = pytest.mark.integration


async def _add_doc(session, ws_id, status=DocumentProcessingStatus.INDEXED) -> uuid.UUID:
    ws = await session.get(Workspace, ws_id)
    content = DocumentContent(
        content_hash=uuid.uuid4().hex + uuid.uuid4().hex,
        mime_type="application/pdf",
        raw_storage_uri="s3://x",
        file_size_bytes=1,
        status=status,
    )
    session.add(content)
    await session.flush()
    doc = SourceDocument(
        application_id=ws.credit_application_id,
        workspace_id=ws_id,
        content_id=content.content_id,
        doc_title="d",
        source_url=f"dms://{uuid.uuid4()}",
    )
    session.add(doc)
    await session.commit()
    return doc.doc_id


@integ
async def test_fingerprint_stable_changes_on_new_doc_and_ignores_unfinished(session):
    env = await _seed(session, with_template=False)
    empty = await compute_workspace_fingerprint(session, env.ws_id)
    assert len(empty) == 64 and empty == await compute_workspace_fingerprint(session, env.ws_id)

    await _add_doc(session, env.ws_id)
    one = await compute_workspace_fingerprint(session, env.ws_id)
    assert one != empty and one == await compute_workspace_fingerprint(session, env.ws_id)

    # tài liệu chưa xong / lỗi không làm đổi fingerprint
    await _add_doc(session, env.ws_id, DocumentProcessingStatus.PENDING)
    await _add_doc(session, env.ws_id, DocumentProcessingStatus.FAILED)
    assert await compute_workspace_fingerprint(session, env.ws_id) == one

    await _add_doc(session, env.ws_id)
    assert await compute_workspace_fingerprint(session, env.ws_id) != one


@integ
async def test_fingerprint_is_per_workspace(session):
    a = await _seed(session, with_template=False)
    b = await _seed(session, with_template=False)
    await _add_doc(session, a.ws_id)
    assert await compute_workspace_fingerprint(session, a.ws_id) != await compute_workspace_fingerprint(session, b.ws_id)


@integ
async def test_is_stale_lifecycle(session):
    env = await _seed(session)
    svc = OverviewService(session)
    assert all(s.result is None for s in (await svc.get_overview(env.ws_id)).sections)  # chưa có kết quả -> không stale

    await _add_doc(session, env.ws_id)
    await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation())
    rows = (await session.scalars(select(WorkspaceOverviewSection).where(WorkspaceOverviewSection.workspace_id == env.ws_id))).all()
    assert len(rows) == 2 and all(r.source_fingerprint and len(r.source_fingerprint) == 64 for r in rows)

    out = await svc.get_overview(env.ws_id)
    assert all(s.result is not None and s.result.is_stale is False for s in out.sections)

    await _add_doc(session, env.ws_id)  # tài liệu mới xong
    out = await svc.get_overview(env.ws_id)
    assert all(s.result is not None and s.result.is_stale is True for s in out.sections)

    await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation())
    out = await svc.get_overview(env.ws_id)
    assert all(s.result is not None and s.result.is_stale is False for s in out.sections)


@integ
async def test_null_fingerprint_is_never_stale(session):
    env = await _seed(session)
    await run_generation(env.ws_id, env.section_ids, env.analyst_id, conversation_service=FakeConversation())
    for r in (await session.scalars(select(WorkspaceOverviewSection).where(WorkspaceOverviewSection.workspace_id == env.ws_id))).all():
        r.source_fingerprint = None
    await session.commit()
    await _add_doc(session, env.ws_id)
    out = await OverviewService(session).get_overview(env.ws_id)
    assert all(s.result is not None and s.result.is_stale is False for s in out.sections)
