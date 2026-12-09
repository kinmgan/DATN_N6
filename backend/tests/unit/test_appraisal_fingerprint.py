"""Fingerprint workspace: ổn định, đổi khi có tài liệu mới xử lý xong."""

from __future__ import annotations

import uuid

import pytest

from app.core.enums import DocumentProcessingStatus
from app.modules.appraisal.services.fingerprint import compute_workspace_fingerprint
from app.modules.knowledge.models import DocumentContent
from app.modules.workspace.models import SourceDocument, Workspace
from tests.workspace_seed import _seed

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
    env = await _seed(session)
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
    a = await _seed(session)
    b = await _seed(session)
    await _add_doc(session, a.ws_id)
    assert await compute_workspace_fingerprint(session, a.ws_id) != await compute_workspace_fingerprint(session, b.ws_id)
