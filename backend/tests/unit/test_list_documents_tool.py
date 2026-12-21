"""Unit tests cho `ListDocumentsTool` (khối thống kê `summary`) và quy tắc đối thoại đa lượt trong `SYSTEM_PROMPT`."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import date
from types import SimpleNamespace
from typing import Any

from app.core.enums import DocumentProcessingStatus
from app.modules.investigation.agent.prompts import SYSTEM_PROMPT
from app.modules.investigation.tools.list_documents import ListDocumentsTool


class _FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return list(self._rows)


class _FakeSession:
    def __init__(self, ws_rows: list[Any], kn_rows: list[Any]) -> None:
        self._ws_rows = ws_rows
        self._kn_rows = kn_rows

    async def execute(self, stmt: Any) -> _FakeResult:
        sql_text = str(stmt).lower()
        if "source_documents" in sql_text:
            return _FakeResult(self._ws_rows)
        return _FakeResult(self._kn_rows)


def _make_session_factory(ws_rows: list[Any], kn_rows: list[Any]):
    @asynccontextmanager
    async def _factory():
        yield _FakeSession(ws_rows, kn_rows)

    return _factory


def _ws_row(title: str, doc_type: str | None, pages: int = 10) -> SimpleNamespace:
    return SimpleNamespace(
        doc_id=uuid.uuid4(),
        doc_title=title,
        document_type=doc_type,
        content_id=uuid.uuid4(),
        page_count=pages,
        status=DocumentProcessingStatus.INDEXED,
    )


def _kn_row(title: str, category: str | None, pages: int = 20) -> SimpleNamespace:
    return SimpleNamespace(
        doc_id=uuid.uuid4(),
        doc_title=title,
        category_title=category,
        content_id=uuid.uuid4(),
        page_count=pages,
        status=DocumentProcessingStatus.INDEXED,
        effective_date=date(2025, 1, 1),
        expiry_date=None,
    )


async def test_list_documents_all_computes_exact_summary_and_groups_unclassified():
    ws_rows = [
        *[_ws_row(f"Nghị quyết {i}", "Nghị quyết HĐQT", 4) for i in range(1, 7)],
        *[_ws_row(f"BCTC {yr}", "Báo cáo tài chính", 40) for yr in (2024, 2025, 2026)],
        _ws_row("Tài liệu bổ sung chưa gán loại", None, 2),
        _ws_row("Phụ lục trắng loại", "   ", 1),
    ]
    kn_rows = [
        *[_kn_row(f"Playbook {i}", "Playbook phương pháp thẩm định") for i in range(1, 7)],
        *[_kn_row(f"Thông tư {i}", "Pháp luật & văn bản pháp quy") for i in range(1, 3)],
    ]

    tool = ListDocumentsTool(
        uuid.uuid4(),
        session_factory=_make_session_factory(ws_rows, kn_rows),
    )
    res = await tool.run(scope="all")

    assert not res.is_error
    summary = res.content["summary"]
    assert summary == {
        "workspace_documents_count": 11,
        "workspace_counts_by_type": {
            "Nghị quyết HĐQT": 6,
            "Báo cáo tài chính": 3,
            "Chưa phân loại": 2,
        },
        "knowledge_documents_count": 8,
        "knowledge_counts_by_category": {
            "Playbook phương pháp thẩm định": 6,
            "Pháp luật & văn bản pháp quy": 2,
        },
        "combined_total_count": 19,
    }
    assert sum(summary["workspace_counts_by_type"].values()) == summary["workspace_documents_count"]
    assert sum(summary["knowledge_counts_by_category"].values()) == summary["knowledge_documents_count"]
    assert len(res.content["workspace_documents"]) == 11
    assert len(res.content["knowledge_documents"]) == 8


async def test_list_documents_single_scope_only_includes_requested_summary():
    ws_rows = [_ws_row("BCTC 2025", "Báo cáo tài chính")]
    kn_rows = [_kn_row("Playbook M04", "Playbook phương pháp thẩm định")]
    factory = _make_session_factory(ws_rows, kn_rows)

    ws_res = await ListDocumentsTool(uuid.uuid4(), session_factory=factory).run(scope="workspace")
    assert ws_res.content["summary"] == {
        "workspace_documents_count": 1,
        "workspace_counts_by_type": {"Báo cáo tài chính": 1},
    }
    assert ws_res.content["knowledge_documents"] == []

    kn_res = await ListDocumentsTool(uuid.uuid4(), session_factory=factory).run(scope="knowledge")
    assert kn_res.content["summary"] == {
        "knowledge_documents_count": 1,
        "knowledge_counts_by_category": {"Playbook phương pháp thẩm định": 1},
    }
    assert kn_res.content["workspace_documents"] == []


async def test_list_documents_rejects_invalid_scope():
    tool = ListDocumentsTool(uuid.uuid4(), session_factory=_make_session_factory([], []))
    res = await tool.run(scope="invalid")

    assert res.is_error
    assert "scope" in res.content["error"]


def test_system_prompt_includes_multi_turn_followup_and_summary_grounding():
    assert "QUY TẮC ĐỐI THOẠI ĐA LƯỢT & XỬ LÝ CÂU HỎI NỐI TIẾP" in SYSTEM_PROMPT
    assert "workspace_documents_count" in ListDocumentsTool.description
    assert "thẳng thắn xác nhận và đính chính" in SYSTEM_PROMPT
