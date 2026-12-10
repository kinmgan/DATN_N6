"""Unit test cho `InvestigationService.complete_run_and_turn` khi có `fields` (sinh section thẩm định).

Kiểm tra: evidence của ô được lưu SAU evidence nhận xét; callback `on_run_finished` nhận đúng
danh sách ô và map chỉ số ô -> evidence_id; ô không có evidence không vào map; lỗi callback làm
lỗi cả lượt (không chốt nửa vời); chat (không truyền `fields`) không gọi callback.
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.enums import TerminationReason, TurnStatus
from app.modules.investigation.agent.state import (
    ParsedCitation,
    ParsedEvidence,
    ParsedFieldValue,
)
from app.modules.investigation.services import investigation_service as svc


class _Recorder:
    def __init__(self) -> None:
        self.evidence_order: list[str] = []
        self.citations: list[object] = []
        self.refs: list[object] = []
        self.turn_status: TurnStatus | None = None


def _install_fakes(monkeypatch: pytest.MonkeyPatch, rec: _Recorder) -> None:
    @asynccontextmanager
    async def fake_session_scope():
        yield AsyncMock()

    class FakeRunRepo:
        def __init__(self, session) -> None:
            pass

        async def get_or_raise(self, run_id):
            return SimpleNamespace(created_at=datetime.now(UTC))

        async def update(self, obj, **values):
            return obj

    class FakeTurnRepo:
        def __init__(self, session) -> None:
            pass

        async def get_or_raise(self, turn_id):
            return SimpleNamespace(status=TurnStatus.PROCESSING)

        async def update(self, obj, **values):
            rec.turn_status = values.get("status")
            return obj

    class FakeEvidenceRepo:
        def __init__(self, session) -> None:
            pass

        async def add(self, obj, *, flush=True):
            rec.evidence_order.append(obj.extracted_content)
            return obj

    class FakeCitationRepo:
        def __init__(self, session) -> None:
            pass

        async def add(self, obj, *, flush=True):
            if obj.citation_id is None:
                obj.citation_id = uuid.uuid4()
            rec.citations.append(obj)
            return obj

    class FakeCitationRefRepo:
        def __init__(self, session) -> None:
            pass

        async def add(self, obj, *, flush=True):
            rec.refs.append(obj)
            return obj

    monkeypatch.setattr(svc, "session_scope", fake_session_scope)
    monkeypatch.setattr(svc, "InvestigationRunRepository", FakeRunRepo)
    monkeypatch.setattr(svc, "InteractionTurnRepository", FakeTurnRepo)
    monkeypatch.setattr(svc, "EvidenceRepository", FakeEvidenceRepo)
    monkeypatch.setattr(svc, "CitationRepository", FakeCitationRepo)
    monkeypatch.setattr(svc, "CitationReferenceRepository", FakeCitationRefRepo)


def _ev(text: str) -> ParsedEvidence:
    return ParsedEvidence(
        extracted_content=text,
        reasoning_notes=None,
        confidence_score=None,
        citations=[ParsedCitation(chunk_id=uuid.uuid4(), quote_snippet="q")],
    )


async def _run(service: svc.InvestigationService, **kwargs):
    return await service.complete_run_and_turn(
        run_id=uuid.uuid4(),
        turn_id=uuid.uuid4(),
        final_answer="Trả lời [1].",
        termination=TerminationReason.GOAL_REACHED,
        steps=2,
        **kwargs,
    )


@pytest.mark.asyncio
async def test_field_evidence_is_stored_after_commentary_and_map_is_passed(monkeypatch):
    rec = _Recorder()
    _install_fakes(monkeypatch, rec)
    service = svc.InvestigationService(llm=AsyncMock())

    commentary = [_ev("nhận xét 1"), _ev("nhận xét 2")]
    field_ok = ParsedFieldValue(
        code="revenue", period="2025", row=None, raw_value="1", evidence=_ev("Doanh thu 2025: 1")
    )
    field_none = ParsedFieldValue(code="revenue", period="2024", row=None, raw_value="2", evidence=None)
    field_ok2 = ParsedFieldValue(
        code="revenue", period="2023", row=None, raw_value="3", evidence=_ev("Doanh thu 2023: 3")
    )
    fields = [field_ok, field_none, field_ok2]

    seen: dict = {}

    async def on_finished(session, run_id, got_fields, invalid, id_map):
        seen["fields"] = got_fields
        seen["invalid"] = invalid
        seen["map"] = dict(id_map)

    await _run(
        service,
        evidences=commentary,
        fields=fields,
        fields_invalid=False,
        on_run_finished=on_finished,
    )

    assert rec.evidence_order == [
        "nhận xét 1",
        "nhận xét 2",
        "Doanh thu 2025: 1",
        "Doanh thu 2023: 3",
    ]
    assert seen["fields"] == fields
    assert seen["invalid"] is False
    assert set(seen["map"].keys()) == {0, 2}
    assert rec.turn_status == TurnStatus.COMPLETED


@pytest.mark.asyncio
async def test_chat_without_fields_does_not_call_callback(monkeypatch):
    rec = _Recorder()
    _install_fakes(monkeypatch, rec)
    service = svc.InvestigationService(llm=AsyncMock())
    called = []

    async def on_finished(*args):
        called.append(args)

    await _run(service, evidences=[_ev("chat 1")], on_run_finished=on_finished)

    assert called == []
    assert rec.evidence_order == ["chat 1"]


@pytest.mark.asyncio
async def test_fields_invalid_is_forwarded_with_empty_fields(monkeypatch):
    rec = _Recorder()
    _install_fakes(monkeypatch, rec)
    service = svc.InvestigationService(llm=AsyncMock())
    seen: dict = {}

    async def on_finished(session, run_id, got_fields, invalid, id_map):
        seen.update(fields=got_fields, invalid=invalid, map=dict(id_map))

    await _run(service, evidences=[], fields=[], fields_invalid=True, on_run_finished=on_finished)

    assert seen == {"fields": [], "invalid": True, "map": {}}


@pytest.mark.asyncio
async def test_callback_error_propagates_so_turn_is_not_completed(monkeypatch):
    rec = _Recorder()
    _install_fakes(monkeypatch, rec)
    service = svc.InvestigationService(llm=AsyncMock())

    async def boom(*args):
        raise RuntimeError("ghi trạng thái thất bại")

    with pytest.raises(RuntimeError, match="ghi trạng thái thất bại"):
        await _run(
            service,
            evidences=[],
            fields=[ParsedFieldValue(code="revenue", period="2025", row=None, raw_value="1", evidence=_ev("x"))],
            on_run_finished=boom,
        )
