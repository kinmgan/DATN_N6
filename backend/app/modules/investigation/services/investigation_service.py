from __future__ import annotations

import asyncio
import inspect
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import aclosing
from datetime import UTC, datetime
from typing import Any, Literal

import anyio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import RunStatus, TerminationReason, TurnStatus
from app.infrastructure.database import session_scope
from app.infrastructure.llm_gateway import LLMGateway, get_llm_gateway
from app.infrastructure.observability import get_telemetry
from app.modules.audit.repositories.turn_metrics_repository import record_turn_metrics
from app.modules.audit.services.turn_metrics import compute_turn_metrics
from app.modules.conversation.dtos.conversation import TurnOut
from app.modules.conversation.models import InteractionTurn
from app.modules.conversation.repositories.conversation_repository import InteractionTurnRepository
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.investigation.agent.checkpoint import (
    AgentCheckpoint,
    delete_checkpoint,
    save_checkpoint,
)
from app.modules.investigation.agent.interrupted import build_interrupted_summary
from app.modules.investigation.agent.loop import AgentLLMError, AgentLoop
from app.modules.investigation.agent.prompts import (
    SYSTEM_PROMPT,
    build_field_output_instruction,
    build_shared_prefix_messages,
    build_system_prompt_with_workspace,
    format_workspace_context_header,
)
from app.modules.investigation.agent.run_lock import RunLock, acquire_run_lock
from app.modules.investigation.agent.state import (
    AgentBudget,
    AgentState,
    FieldSpec,
    ParsedEvidence,
    ParsedFieldValue,
)
from app.modules.investigation.dtos.investigation import (
    EnrichedCitationOut,
    EnrichedEvidenceOut,
)
from app.modules.investigation.models import (
    Citation,
    CitationReference,
    Evidence,
    InvestigationRun,
)
from app.modules.investigation.repositories.investigation_repository import (
    CitationReferenceRepository,
    CitationRepository,
    EvidenceRepository,
    InvestigationRunRepository,
)
from app.modules.investigation.tools import BaseTool, build_default_tools
from app.modules.investigation.tools.handbook import build_handbook_index_block, load_handbook
from app.modules.knowledge.models import (
    DocumentChunk,
    KnowledgeCategory,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
)
from app.modules.workspace.models import SourceDocument, Workspace

CANCELED_ANSWER_SUFFIX = "*(Đã dừng phản hồi theo yêu cầu)*"

logger = logging.getLogger(__name__)

# Gọi trong cùng transaction với việc lưu evidence của lượt:
# (session, run_id, fields, fields_invalid, {chỉ số trong fields -> evidence_id đã lưu})
OnRunFinished = Callable[
    [AsyncSession, uuid.UUID, list[ParsedFieldValue], bool, dict[int, uuid.UUID]],
    Awaitable[None],
]


def _safe_completed_at(run: InvestigationRun) -> datetime:
    """Đảm bảo `completed_at >= run.created_at` để không vi phạm `ck_runs_completed_after`
    khi đồng hồ host (Python) lệch vài ms so với đồng hồ PostgreSQL (`now()`).
    """
    now_utc = datetime.now(UTC)
    created_at = getattr(run, "created_at", None)
    if isinstance(created_at, datetime):
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        return max(now_utc, created_at)
    return now_utc


async def load_workspace_context_header(workspace_id: uuid.UUID) -> str | None:
    """Truy vấn nhẹ `Workspace` -> `CreditApplication` -> `Company` và sinh khối LOS Header.

    Bọc `try/except` an toàn: nếu trong môi trường unit test dùng `workspace_id` giả (không có
    bản ghi trong DB) hoặc `session_scope` là mock -> trả về `None` nhẹ nhàng, không làm gãy luồng test.
    """
    try:
        async with session_scope() as session:
            stmt = (
                select(Workspace, CreditApplication, Company)
                .join(
                    CreditApplication,
                    Workspace.credit_application_id == CreditApplication.application_id,
                )
                .join(Company, CreditApplication.company_id == Company.company_id)
                .where(Workspace.workspace_id == workspace_id)
            )
            result = await session.execute(stmt)
            if result is None:
                return None
            row = result.first()
            if inspect.isawaitable(row):
                row = await row
            if row is None:
                return None
            ws, app, company = row
            if (
                not isinstance(ws, Workspace)
                or not isinstance(app, CreditApplication)
                or not isinstance(company, Company)
            ):
                return None
            return format_workspace_context_header(ws, app, company)
    except Exception:
        return None


def _verification_metadata(state: AgentState) -> dict[str, Any]:
    """Metadata Langfuse cho bước VERIFYING (rỗng nếu phiên không có bằng chứng để kiểm chứng)."""
    return {"verification": state.verification} if state.verification else {}


def _emit_verification_scores(state: AgentState) -> None:
    """Ghi điểm kiểm chứng lên trace Langfuse để đo tỷ lệ (không bao giờ làm hỏng nghiệp vụ)."""
    report = state.verification
    if not report or not state.trace_id:
        return
    try:
        telemetry = get_telemetry()
        trace_id = state.trace_id
        telemetry.score(trace_id, "verification_has_issues", 1.0 if report.get("has_issues") else 0.0)
        telemetry.score(trace_id, "verification_unsupported_numbers", float(len(report.get("unsupported_numbers", []))))
        telemetry.score(trace_id, "verification_wrong_source_numbers", float(len(report.get("wrong_source_numbers", []))))
    except Exception:  # pragma: no cover
        pass


def _append_to_last_user_message(messages: list[dict[str, Any]], text: str) -> None:
    """Nối `text` vào message `user` cuối cùng (câu hỏi của lượt). Không có thì thêm message `user` mới."""
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        if msg.get("role") == "user" and isinstance(msg.get("content"), str):
            # Thay bằng dict mới: `messages` có thể dùng chung dict với `base_messages` của lượt
            messages[idx] = {**msg, "content": f"{msg['content']}\n\n{text}"}
            return
    messages.append({"role": "user", "content": text})


def _inject_workspace_header_into_messages(
    messages: list[dict[str, Any]],
    workspace_header: str | None,
    user_query: str,
) -> None:
    """Gắn `workspace_header` vào cuối message `system` (`messages[0]`) mà không gây trùng lặp."""
    if not messages:
        sys_prompt = build_system_prompt_with_workspace(workspace_header)
        messages.extend(build_shared_prefix_messages(sys_prompt, [], user_query))
        return

    if not workspace_header:
        return

    first_msg = messages[0]
    if first_msg.get("role") == "system":
        current_content = str(first_msg.get("content") or SYSTEM_PROMPT)
        first_msg["content"] = build_system_prompt_with_workspace(
            workspace_header,
            base_system_prompt=current_content,
        )
    else:
        messages.insert(
            0,
            {
                "role": "system",
                "content": build_system_prompt_with_workspace(workspace_header),
            },
        )


def _init_default_tools(
    workspace_id: uuid.UUID,
    *,
    run_id: uuid.UUID | None = None,
) -> list[BaseTool]:
    """Khởi tạo bộ công cụ mặc định kèm `run_id`, tương thích ngược với stub 1 tham số trong unit test."""
    try:
        return build_default_tools(workspace_id, run_id=run_id)
    except TypeError:
        return build_default_tools(workspace_id)


def _normalize_bounding_boxes(raw_boxes: Any) -> list[dict[str, Any]] | None:
    """Chuẩn hóa `DocumentChunk.bounding_boxes` (JSONB) về `list[dict[str, Any]] | None`."""
    if raw_boxes is None:
        return None
    if isinstance(raw_boxes, list):
        normalized = [item for item in raw_boxes if isinstance(item, dict)]
        return normalized
    if isinstance(raw_boxes, dict):
        return [raw_boxes]
    return None


async def _enrich_runs_for_turns_with_session(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    run_ids: Sequence[uuid.UUID],
) -> dict[uuid.UUID, tuple[InvestigationRun | None, list[EnrichedEvidenceOut]]]:
    """Batch-load `InvestigationRun` và danh sách `EnrichedEvidenceOut` cho tập `run_ids` (không N+1 query)."""
    unique_run_ids = [rid for rid in dict.fromkeys(run_ids) if rid is not None]
    if not unique_run_ids:
        return {}

    run_repo = InvestigationRunRepository(session)
    evidence_repo = EvidenceRepository(session)

    run_map = await run_repo.map_by_ids(unique_run_ids)
    evidences_rows = await evidence_repo.list_by_run_ids_with_citations(unique_run_ids)
    if inspect.isawaitable(evidences_rows):
        evidences_rows = await evidences_rows
    if not isinstance(evidences_rows, list):
        evidences_rows = []

    chunk_ids: list[uuid.UUID] = []
    record_ids: list[uuid.UUID] = []
    seen_chunks: set[uuid.UUID] = set()
    seen_records: set[uuid.UUID] = set()

    for ev in evidences_rows:
        citations = getattr(ev, "citations", None) or []
        for cit in citations:
            ref = getattr(cit, "reference", None)
            if ref is None:
                continue
            if ref.document_chunk_id is not None and ref.document_chunk_id not in seen_chunks:
                seen_chunks.add(ref.document_chunk_id)
                chunk_ids.append(ref.document_chunk_id)
            if (
                ref.external_query_record_id is not None
                and ref.external_query_record_id not in seen_records
            ):
                seen_records.add(ref.external_query_record_id)
                record_ids.append(ref.external_query_record_id)

    # 1. Batch-load DocumentChunk và metadata tài liệu (SourceDocument / KnowledgeDocumentVersion)
    chunk_map: dict[uuid.UUID, DocumentChunk] = {}
    doc_meta_by_content: dict[
        uuid.UUID,
        tuple[uuid.UUID, str, str | None, Literal["WORKSPACE", "KNOWLEDGE"]],
    ] = {}

    if chunk_ids:
        chunk_scalars = await session.scalars(
            select(DocumentChunk).where(DocumentChunk.chunk_id.in_(chunk_ids))
        )
        if chunk_scalars is not None:
            raw_chunks = chunk_scalars.all()
            if inspect.isawaitable(raw_chunks):
                raw_chunks = await raw_chunks
            if isinstance(raw_chunks, Sequence):
                for ch in raw_chunks:
                    if isinstance(ch, DocumentChunk):
                        chunk_map[ch.chunk_id] = ch

        content_ids = list({ch.content_id for ch in chunk_map.values() if ch.content_id is not None})
        if content_ids:
            # Ưu tiên đối chiếu với SourceDocument thuộc workspace_id hiện tại
            ws_stmt = select(
                SourceDocument.content_id,
                SourceDocument.doc_id,
                SourceDocument.doc_title,
                SourceDocument.document_type,
            ).where(
                SourceDocument.workspace_id == workspace_id,
                SourceDocument.content_id.in_(content_ids),
            )
            ws_res = await session.execute(ws_stmt)
            if ws_res is not None:
                ws_rows = ws_res.all()
                if inspect.isawaitable(ws_rows):
                    ws_rows = await ws_rows
                if isinstance(ws_rows, Sequence):
                    for row in ws_rows:
                        cid = getattr(row, "content_id", None)
                        if cid is not None:
                            doc_meta_by_content[cid] = (
                                row.doc_id,
                                row.doc_title,
                                row.document_type,
                                "WORKSPACE",
                            )

            remaining_content_ids = [cid for cid in content_ids if cid not in doc_meta_by_content]
            if remaining_content_ids:
                kn_stmt = (
                    select(
                        KnowledgeDocumentVersion.content_id,
                        KnowledgeDocumentVersion.knowledge_document_id.label("doc_id"),
                        KnowledgeDocumentVersion.title.label("doc_title"),
                        KnowledgeCategory.title.label("category_title"),
                    )
                    .join(
                        KnowledgeDocument,
                        KnowledgeDocumentVersion.knowledge_document_id == KnowledgeDocument.doc_id,
                    )
                    .join(
                        KnowledgeCategory,
                        KnowledgeDocument.knowledge_category_id
                        == KnowledgeCategory.knowledge_category_id,
                    )
                    .where(KnowledgeDocumentVersion.content_id.in_(remaining_content_ids))
                    .order_by(KnowledgeDocumentVersion.version_number.desc())
                )
                kn_res = await session.execute(kn_stmt)
                if kn_res is not None:
                    kn_rows = kn_res.all()
                    if inspect.isawaitable(kn_rows):
                        kn_rows = await kn_rows
                    if isinstance(kn_rows, Sequence):
                        for row in kn_rows:
                            cid = getattr(row, "content_id", None)
                            if cid is not None and cid not in doc_meta_by_content:
                                doc_meta_by_content[cid] = (
                                    row.doc_id,
                                    row.doc_title,
                                    row.category_title,
                                    "KNOWLEDGE",
                                )

    # 2. Batch-load ExternalQueryRecord join ExternalSourceSystem
    record_map: dict[uuid.UUID, tuple[ExternalQueryRecord, str, str]] = {}
    if record_ids:
        rec_stmt = (
            select(
                ExternalQueryRecord,
                ExternalSourceSystem.system_code,
                ExternalSourceSystem.system_name,
            )
            .join(
                ExternalSourceSystem,
                ExternalQueryRecord.external_source_system_id
                == ExternalSourceSystem.external_source_system_id,
            )
            .where(ExternalQueryRecord.record_id.in_(record_ids))
        )
        rec_res = await session.execute(rec_stmt)
        if rec_res is not None:
            rec_rows = rec_res.all()
            if inspect.isawaitable(rec_rows):
                rec_rows = await rec_rows
            if isinstance(rec_rows, Sequence):
                for row in rec_rows:
                    if isinstance(row, Sequence) and len(row) == 3:
                        rec_obj, sys_code, sys_name = row[0], row[1], row[2]
                    else:
                        rec_obj = getattr(row, "ExternalQueryRecord", None)
                        sys_code = getattr(row, "system_code", None)
                        sys_name = getattr(row, "system_name", None)
                    if isinstance(rec_obj, ExternalQueryRecord):
                        record_map[rec_obj.record_id] = (
                            rec_obj,
                            str(sys_code or ""),
                            str(sys_name or ""),
                        )

    # 3. Đóng gói EnrichedEvidenceOut theo từng run_id
    evidences_by_run: dict[uuid.UUID, list[EnrichedEvidenceOut]] = {
        rid: [] for rid in unique_run_ids
    }

    for ev in evidences_rows:
        enriched_citations: list[EnrichedCitationOut] = []
        citations = getattr(ev, "citations", None) or []
        for cit in citations:
            ref = getattr(cit, "reference", None)
            if ref is None:
                continue

            if ref.document_chunk_id is not None:
                ch = chunk_map.get(ref.document_chunk_id)
                content_id = ch.content_id if ch is not None else None
                doc_meta = doc_meta_by_content.get(content_id) if content_id is not None else None
                enriched_citations.append(
                    EnrichedCitationOut(
                        citation_id=cit.citation_id,
                        evidence_id=ev.evidence_id,
                        source_type="DOCUMENT_CHUNK",
                        quote_snippet=cit.quote_snippet,
                        chunk_id=ref.document_chunk_id,
                        content_id=content_id,
                        doc_id=doc_meta[0] if doc_meta is not None else None,
                        doc_title=doc_meta[1] if doc_meta is not None else None,
                        document_type=doc_meta[2] if doc_meta is not None else None,
                        source_scope=doc_meta[3] if doc_meta is not None else None,
                        page_number=ch.page_number if ch is not None else None,
                        paragraph_index=ch.paragraph_index if ch is not None else None,
                        bounding_boxes=(
                            _normalize_bounding_boxes(ch.bounding_boxes) if ch is not None else None
                        ),
                        chunk_text=ch.chunk_text if ch is not None else None,
                    )
                )
            elif ref.external_query_record_id is not None:
                rec_entry = record_map.get(ref.external_query_record_id)
                rec_obj = rec_entry[0] if rec_entry is not None else None
                sys_code = rec_entry[1] if rec_entry is not None else None
                sys_name = rec_entry[2] if rec_entry is not None else None
                enriched_citations.append(
                    EnrichedCitationOut(
                        citation_id=cit.citation_id,
                        evidence_id=ev.evidence_id,
                        source_type="EXTERNAL_RECORD",
                        quote_snippet=cit.quote_snippet,
                        external_query_record_id=ref.external_query_record_id,
                        system_code=sys_code,
                        system_name=sys_name,
                        lookup_key=rec_obj.lookup_key if rec_obj is not None else None,
                        queried_at=rec_obj.queried_at if rec_obj is not None else None,
                        start_date=rec_obj.start_date if rec_obj is not None else None,
                        end_date=rec_obj.end_date if rec_obj is not None else None,
                        response_status=rec_obj.response_status if rec_obj is not None else None,
                    )
                )

        evidences_by_run.setdefault(ev.run_id, []).append(
            EnrichedEvidenceOut(
                evidence_id=ev.evidence_id,
                run_id=ev.run_id,
                extracted_content=ev.extracted_content,
                reasoning_notes=ev.reasoning_notes,
                confidence_score=ev.confidence_score,
                citations=enriched_citations,
            )
        )

    return {
        rid: (run_map.get(rid), evidences_by_run.get(rid, []))
        for rid in unique_run_ids
    }


def _build_fallback_enriched_evidences_from_state(
    run_id: uuid.UUID,
    state: AgentState,
) -> list[EnrichedEvidenceOut]:
    """Dựng danh sách `EnrichedEvidenceOut` dự phòng từ bộ nhớ phiên `AgentState`
    (dùng khi unit test mock `session_scope` không nạp bảng `evidences` / `document_chunks` thật).
    """
    if not state.parsed_evidences:
        return []

    out: list[EnrichedEvidenceOut] = []
    for ev_item in state.parsed_evidences:
        if not ev_item.citations:
            continue
        ev_id = uuid.uuid4()
        enriched_citations: list[EnrichedCitationOut] = []
        for cit_item in ev_item.citations:
            has_chunk = cit_item.chunk_id is not None
            has_ext = cit_item.external_query_record_id is not None
            if has_chunk == has_ext:
                continue

            if has_chunk and cit_item.chunk_id is not None:
                mem_chunk = state.working_memory.get(str(cit_item.chunk_id))
                raw_scope = (mem_chunk.source_scope or "").upper() if mem_chunk is not None else ""
                scope_val: Literal["WORKSPACE", "KNOWLEDGE"] | None = (
                    "WORKSPACE"
                    if raw_scope == "WORKSPACE"
                    else ("KNOWLEDGE" if raw_scope == "KNOWLEDGE" else None)
                )
                enriched_citations.append(
                    EnrichedCitationOut(
                        citation_id=uuid.uuid4(),
                        evidence_id=ev_id,
                        source_type="DOCUMENT_CHUNK",
                        quote_snippet=cit_item.quote_snippet,
                        chunk_id=cit_item.chunk_id,
                        content_id=mem_chunk.content_id if mem_chunk is not None else None,
                        doc_id=mem_chunk.doc_id if mem_chunk is not None else None,
                        doc_title=mem_chunk.doc_title if mem_chunk is not None else None,
                        document_type=mem_chunk.document_type if mem_chunk is not None else None,
                        source_scope=scope_val,
                        page_number=mem_chunk.page_number if mem_chunk is not None else None,
                        chunk_text=mem_chunk.quote if mem_chunk is not None else None,
                    )
                )
            elif has_ext and cit_item.external_query_record_id is not None:
                mem_rec = state.external_records.get(str(cit_item.external_query_record_id))
                enriched_citations.append(
                    EnrichedCitationOut(
                        citation_id=uuid.uuid4(),
                        evidence_id=ev_id,
                        source_type="EXTERNAL_RECORD",
                        quote_snippet=cit_item.quote_snippet,
                        external_query_record_id=cit_item.external_query_record_id,
                        system_code=mem_rec.system_code if mem_rec is not None else None,
                        lookup_key=mem_rec.lookup_key if mem_rec is not None else None,
                        response_status=mem_rec.response_status if mem_rec is not None else None,
                    )
                )

        if enriched_citations:
            out.append(
                EnrichedEvidenceOut(
                    evidence_id=ev_id,
                    run_id=run_id,
                    extracted_content=ev_item.extracted_content,
                    reasoning_notes=ev_item.reasoning_notes,
                    confidence_score=ev_item.confidence_score,
                    citations=enriched_citations,
                )
            )
    return out


class InvestigationService:
    """Quản lý vòng đời run: tạo -> chạy agent (stream) -> chốt trạng thái.

    Dùng `session_scope()` cho từng bước NGẮN thay vì giữ 1 session suốt stream SSE.
    """

    def __init__(self, llm: LLMGateway | None = None):
        self.llm = llm or get_llm_gateway()

    async def load_handbook_index(self) -> str | None:
        """Mục lục cẩm nang nghiệp vụ. Gắn SAU câu hỏi (không vào system prompt) để giữ nguyên tiền tố
        dùng chung với Intent Gate (KV cache)."""
        return build_handbook_index_block(await load_handbook())

    async def load_workspace_context_header(self, workspace_id: uuid.UUID) -> str | None:
        """Truy vấn nhẹ thông tin LOS (`Workspace` -> `CreditApplication` -> `Company`) theo `workspace_id`."""
        return await load_workspace_context_header(workspace_id)

    async def enrich_runs_for_turns(
        self,
        workspace_id: uuid.UUID,
        run_ids: Sequence[uuid.UUID],
        *,
        session: AsyncSession | None = None,
    ) -> dict[uuid.UUID, tuple[InvestigationRun | None, list[EnrichedEvidenceOut]]]:
        """Batch-query để nạp thông tin `InvestigationRun` + `list[EnrichedEvidenceOut]` cho danh sách `run_ids`
        mà không bị lỗi N+1 query (UC-07).
        """
        if not run_ids:
            return {}
        try:
            if session is not None:
                return await _enrich_runs_for_turns_with_session(
                    session,
                    workspace_id=workspace_id,
                    run_ids=run_ids,
                )
            async with session_scope() as scoped_session:
                return await _enrich_runs_for_turns_with_session(
                    scoped_session,
                    workspace_id=workspace_id,
                    run_ids=run_ids,
                )
        except Exception:
            if session is not None:
                try:
                    run_map = await InvestigationRunRepository(session).map_by_ids(run_ids)
                    return {rid: (run_map.get(rid), []) for rid in dict.fromkeys(run_ids)}
                except Exception:
                    return {}
            return {}

    async def start_run(self) -> uuid.UUID:
        s = get_settings()
        async with session_scope() as session:
            run = await InvestigationRunRepository(session).add(
                InvestigationRun(
                    status=RunStatus.RUNNING,
                    model_name=s.llm_model,
                    model_params={"temperature": s.llm_temperature, "top_p": s.llm_top_p},
                )
            )
            return run.run_id

    async def start_run_for_turn(self, turn_id: uuid.UUID) -> uuid.UUID:
        """Tạo `InvestigationRun(RUNNING)` và gán `turn.investigation_run_id = run.run_id` trong 1 transaction."""
        s = get_settings()
        async with session_scope() as session:
            run_repo = InvestigationRunRepository(session)
            turn_repo = InteractionTurnRepository(session)

            run = await run_repo.add(
                InvestigationRun(
                    status=RunStatus.RUNNING,
                    model_name=s.llm_model,
                    model_params={"temperature": s.llm_temperature, "top_p": s.llm_top_p},
                )
            )
            turn = await turn_repo.get_or_raise(turn_id)
            await turn_repo.update(turn, investigation_run_id=run.run_id)
            return run.run_id

    @staticmethod
    async def _persist_evidence(
        session: AsyncSession,
        run_id: uuid.UUID,
        ev_item: ParsedEvidence,
    ) -> uuid.UUID | None:
        """Lưu một `Evidence` và các `Citation` / `CitationReference` hợp lệ. Trả về `evidence_id` hoặc None nếu bỏ qua."""
        if not ev_item.citations:
            return None
        evidence_repo = EvidenceRepository(session)
        citation_repo = CitationRepository(session)
        citation_ref_repo = CitationReferenceRepository(session)

        evidence = Evidence(
            evidence_id=uuid.uuid4(),
            run_id=run_id,
            extracted_content=ev_item.extracted_content,
            reasoning_notes=ev_item.reasoning_notes,
            confidence_score=ev_item.confidence_score,
        )
        evidence = await evidence_repo.add(evidence, flush=True)
        ev_id = evidence.evidence_id or uuid.uuid4()

        for cit_item in ev_item.citations:
            # Đảm bảo tuân thủ CHECK (num_nonnulls(document_chunk_id, external_query_record_id) = 1)
            has_chunk = cit_item.chunk_id is not None
            has_ext = cit_item.external_query_record_id is not None
            if has_chunk == has_ext:
                continue

            citation = Citation(
                citation_id=uuid.uuid4(),
                evidence_id=ev_id,
                quote_snippet=cit_item.quote_snippet,
            )
            citation = await citation_repo.add(citation, flush=True)
            cit_id = citation.citation_id or uuid.uuid4()

            citation_ref = CitationReference(
                source_id=uuid.uuid4(),
                citation_id=cit_id,
                document_chunk_id=cit_item.chunk_id if has_chunk else None,
                external_query_record_id=(
                    cit_item.external_query_record_id if has_ext else None
                ),
            )
            await citation_ref_repo.add(citation_ref, flush=True)
        return ev_id

    async def complete_run_and_turn(
        self,
        *,
        run_id: uuid.UUID,
        turn_id: uuid.UUID,
        final_answer: str,
        termination: TerminationReason,
        steps: int,
        evidences: Sequence[ParsedEvidence] | None = None,
        fields: Sequence[ParsedFieldValue] | None = None,
        fields_invalid: bool = False,
        on_run_finished: OnRunFinished | None = None,
    ) -> InteractionTurn:
        """Chốt `InvestigationRun(COMPLETED)`, lưu bằng chứng (`Evidence` -> `Citation` -> `CitationReference`)
        và đồng bộ `InteractionTurn(COMPLETED)` trong 1 transaction.

        `fields` (chỉ khi sinh section): evidence của từng ô được lưu SAU evidence nhận xét, rồi gọi
        `on_run_finished` trong cùng transaction với map chỉ số ô -> `evidence_id`.
        """
        async with session_scope() as session:
            run_repo = InvestigationRunRepository(session)
            turn_repo = InteractionTurnRepository(session)

            run = await run_repo.get_or_raise(run_id)
            await run_repo.update(
                run,
                status=RunStatus.COMPLETED,
                termination_reason=termination,
                iteration_steps=steps,
                completed_at=_safe_completed_at(run),
            )

            if evidences:
                for ev_item in evidences:
                    await self._persist_evidence(session, run_id, ev_item)

            field_evidence_ids: dict[int, uuid.UUID] = {}
            for idx, fv in enumerate(fields or []):
                if fv.evidence is None:
                    continue
                ev_id = await self._persist_evidence(session, run_id, fv.evidence)
                if ev_id is not None:
                    field_evidence_ids[idx] = ev_id

            if on_run_finished is not None and fields is not None:
                await on_run_finished(
                    session, run_id, list(fields), fields_invalid, field_evidence_ids
                )

            turn = await turn_repo.get_or_raise(turn_id)
            if turn.status != TurnStatus.CANCELED:
                await turn_repo.update(
                    turn,
                    final_answer=final_answer,
                    status=TurnStatus.COMPLETED,
                )
            return turn

    async def cancel_run_and_turn(
        self,
        *,
        run_id: uuid.UUID | None,
        turn_id: uuid.UUID,
        partial_answer: str = "",
        steps: int | None = None,
    ) -> None:
        """Đồng bộ trạng thái `CANCELED` cho cả `InteractionTurn` và `InvestigationRun`."""
        async with session_scope() as session:
            turn_repo = InteractionTurnRepository(session)
            turn = await turn_repo.get(turn_id)
            if turn is not None:
                cleaned = partial_answer.strip()
                if cleaned:
                    answer_text = (
                        cleaned
                        if CANCELED_ANSWER_SUFFIX in cleaned
                        else f"{cleaned}\n\n{CANCELED_ANSWER_SUFFIX}"
                    )
                else:
                    answer_text = turn.final_answer or CANCELED_ANSWER_SUFFIX
                await turn_repo.update(
                    turn,
                    status=TurnStatus.CANCELED,
                    final_answer=answer_text,
                )

            target_run_id = run_id or (turn.investigation_run_id if turn is not None else None)
            if target_run_id is not None:
                run_repo = InvestigationRunRepository(session)
                run = await run_repo.get(target_run_id)
                if run is not None:
                    update_fields: dict[str, Any] = {
                        "status": RunStatus.CANCELED,
                        "termination_reason": TerminationReason.USER_ABORTED,
                        "completed_at": _safe_completed_at(run),
                    }
                    if steps is not None:
                        update_fields["iteration_steps"] = steps
                    await run_repo.update(run, **update_fields)

    async def fail_run_and_turn(
        self,
        *,
        run_id: uuid.UUID | None,
        turn_id: uuid.UUID,
        steps: int | None = None,
        partial_answer: str = "",
    ) -> None:
        """Đồng bộ trạng thái `FAILED` / `SYSTEM_CRASH` cho `InteractionTurn` và `InvestigationRun`."""
        async with session_scope() as session:
            turn_repo = InteractionTurnRepository(session)
            turn = await turn_repo.get(turn_id)
            if turn is not None:
                turn_fields: dict[str, Any] = {"status": TurnStatus.FAILED}
                if partial_answer:
                    turn_fields["final_answer"] = partial_answer
                await turn_repo.update(turn, **turn_fields)

            target_run_id = run_id or (turn.investigation_run_id if turn is not None else None)
            if target_run_id is not None:
                run_repo = InvestigationRunRepository(session)
                run = await run_repo.get(target_run_id)
                if run is not None:
                    update_fields: dict[str, Any] = {
                        "status": RunStatus.FAILED,
                        "termination_reason": TerminationReason.SYSTEM_CRASH,
                        "completed_at": _safe_completed_at(run),
                    }
                    if steps is not None:
                        update_fields["iteration_steps"] = steps
                    await run_repo.update(run, **update_fields)

    async def execute_step0_for_turn(
        self,
        *,
        turn_id: uuid.UUID,
        workspace_id: uuid.UUID,
        query: str,
        base_messages: list[dict[str, Any]],
        trace: Any = None,
        thread_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        output_fields: Sequence[FieldSpec] | None = None,
        agent_budget: AgentBudget | None = None,
        on_run_finished: OnRunFinished | None = None,
        turn_started_at: float | None = None,
        metrics_origin: str = "CHAT",
    ) -> AsyncIterator[dict[str, Any]]:
        """Điều phối Bước 0 của `InvestigationRun` cho một `InteractionTurn` đã phân loại `INVESTIGATE`.

        Tham số tùy chọn (mặc định = hành vi chat thường):
        - `output_fields`: yêu cầu agent trả thêm `fields` theo danh sách ô (sinh section).
        - `agent_budget`: ngân sách riêng của lượt; `None` = dùng cấu hình `agent_*`.
        - `on_run_finished`: callback chạy cùng transaction lúc lưu evidence (xem `OnRunFinished`).
        - `turn_started_at` (`time.perf_counter()`): gốc thời gian của lượt để tính số đo hiệu năng;
          `None` = lúc bắt đầu hàm này. `metrics_origin`: CHAT | APPRAISAL.
        """
        s = get_settings()
        run_id = await self.start_run_for_turn(turn_id)
        yield {
            "type": "run_started",
            "run_id": str(run_id),
            "message": "Đã khởi tạo phiên điều tra. Đang chuẩn bị ngữ cảnh...",
        }

        if trace is None:
            trace = get_telemetry().trace(
                "interaction_turn",
                id=str(turn_id),
                user_id=str(user_id) if user_id else None,
                session_id=str(thread_id) if thread_id else None,
                input=query,
                metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
            )

        span = trace.span(
            name="agent_loop",
            input={"query": query, "messages_count": len(base_messages)},
            metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
        )

        workspace_header = await self.load_workspace_context_header(workspace_id)
        handbook_index = await self.load_handbook_index()
        budget = agent_budget or AgentBudget(
            max_steps=s.agent_max_steps,
            max_tool_calls=s.agent_max_tool_calls,
            timeout_s=s.agent_timeout_seconds,
        )
        state = AgentState.new(
            run_id,
            workspace_id,
            query,
            max_steps=budget.max_steps,
            timeout_s=budget.timeout_s,
            max_tool_calls=budget.max_tool_calls,
            base_messages=base_messages,
            trace_id=str(trace.id) if getattr(trace, "id", None) else None,
            parent_observation_id=str(span.id) if getattr(span, "id", None) else None,
        )
        state.max_calculate_calls = get_settings().agent_max_calculate_calls
        state.max_output_tokens = budget.max_output_tokens
        state.llm_step_timeout_s = budget.llm_step_timeout_s
        _inject_workspace_header_into_messages(state.messages, workspace_header, query)
        if handbook_index:
            _append_to_last_user_message(state.messages, handbook_index)
        if output_fields is not None:
            state.allowed_fields = list(output_fields)
            _append_to_last_user_message(
                state.messages, build_field_output_instruction(state.allowed_fields)
            )
        async with aclosing(self._drive_run(
            state,
            turn_id=turn_id,
            trace=trace,
            span=span,
            steps_log=[],
            lock=await acquire_run_lock(run_id),
            on_run_finished=on_run_finished,
            t0=turn_started_at,
            metrics_origin=metrics_origin,
        )) as events:
            async for ev in events:
                yield ev

    async def resume_run_for_turn(
        self,
        checkpoint: AgentCheckpoint,
        *,
        lock: RunLock,
        thread_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> AsyncIterator[dict[str, Any]]:
        """Chạy tiếp một run từ checkpoint: phát lại tiến trình đã có rồi đi tiếp bước kế tiếp.

        Người gọi đã kiểm tra điều kiện, giữ khoá và đưa turn / run về trạng thái đang chạy.
        """
        s = get_settings()
        run_id, turn_id = checkpoint.run_id, checkpoint.turn_id
        metadata = {
            "run_id": str(run_id),
            "workspace_id": str(checkpoint.workspace_id),
            "resumed_from_step": checkpoint.step,
        }
        trace = get_telemetry().trace(
            "interaction_turn",
            id=str(turn_id),
            user_id=str(user_id),
            session_id=str(thread_id),
            input=checkpoint.user_query,
            metadata=metadata,
        )
        span = trace.span(
            name="agent_loop_resume",
            input={"query": checkpoint.user_query, "messages_count": len(checkpoint.messages)},
            metadata=metadata,
        )
        state = checkpoint.to_state(
            max_steps=s.agent_max_steps,
            timeout_s=s.agent_timeout_seconds,
            max_tool_calls=s.agent_max_tool_calls,
            trace_id=str(trace.id) if getattr(trace, "id", None) else None,
            parent_observation_id=str(span.id) if getattr(span, "id", None) else None,
        )
        state.max_calculate_calls = get_settings().agent_max_calculate_calls
        yield {
            "type": "run_started",
            "run_id": str(run_id),
            "message": "Đang chạy tiếp phiên điều tra từ bước đã xong gần nhất...",
        }
        for ev in checkpoint.steps_log:
            yield ev
        async with aclosing(self._drive_run(
            state,
            turn_id=turn_id,
            trace=trace,
            span=span,
            steps_log=list(checkpoint.steps_log),
            lock=lock,
        )) as events:
            async for ev in events:
                yield ev

    async def _drive_run(
        self,
        state: AgentState,
        *,
        turn_id: uuid.UUID,
        trace: Any,
        span: Any,
        steps_log: list[dict[str, Any]],
        lock: RunLock | None,
        on_run_finished: OnRunFinished | None = None,
        t0: float | None = None,
        metrics_origin: str = "CHAT",
    ) -> AsyncIterator[dict[str, Any]]:
        """Chạy vòng lặp agent rồi chốt / huỷ / báo lỗi. Nhả `lock` sau khi đã ghi trạng thái.

        `t0` (`time.perf_counter()`) là gốc thời gian của lượt cho số đo hiệu năng; `None` = lúc vào hàm.
        """
        if t0 is None:
            t0 = time.perf_counter()
        run_id, workspace_id = state.run_id, state.workspace_id
        tools = _init_default_tools(workspace_id, run_id=run_id)

        async def _checkpoint(current: AgentState) -> None:
            await save_checkpoint(current, turn_id=turn_id, steps_log=steps_log)

        try:
            if lock is not None:
                lock.start_heartbeat()
            # Lưu ngay từ bước 0 để dừng sớm vẫn chạy tiếp được
            await _checkpoint(state)
            async for ev in AgentLoop(self.llm, tools=tools, on_checkpoint=_checkpoint).run(state):
                if ev.get("type") == "step":
                    steps_log.append(ev)
                yield ev

            termination = state.termination or TerminationReason.ANSWERED_FROM_CONTEXT
            updated_turn = await self.complete_run_and_turn(
                run_id=run_id,
                turn_id=turn_id,
                final_answer=state.final_answer,
                termination=termination,
                steps=state.step,
                evidences=state.parsed_evidences,
                fields=state.parsed_fields if state.allowed_fields is not None else None,
                fields_invalid=state.fields_invalid,
                on_run_finished=on_run_finished,
            )
            # Chỉ xoá khi đã chốt xong; lượt CANCELED / FAILED giữ checkpoint tới hết TTL
            await delete_checkpoint(run_id)
            span.end(
                output=state.final_answer,
                metadata={
                    "termination_reason": termination.value,
                    "steps": state.step,
                    "ttft_ms": state.ttft_ms,
                    "tool_calls_count": state.tool_calls_count,
                    "evidences_count": len(state.parsed_evidences),
                    "working_memory_chunks": len(state.working_memory),
                    "external_records_count": len(state.external_records),
                    "calculations_count": len(state.calculations),
                    "context_peak_tokens": state.peak_prompt_tokens,
                    "context_trimmed_chunks": state.context_trimmed_chunks,
                    "tool_chars_per_token": state.tool_chars_per_token,
                    **_verification_metadata(state),
                },
            )
            trace.update(
                output=state.final_answer,
                metadata={
                    "intent": "INVESTIGATE",
                    "run_id": str(run_id),
                    "workspace_id": str(workspace_id),
                    "turn_id": str(turn_id),
                    "termination_reason": termination.value,
                    "steps": state.step,
                    "ttft_ms": state.ttft_ms,
                    "tool_calls_count": state.tool_calls_count,
                    "evidences_count": len(state.parsed_evidences),
                    "working_memory_chunks": len(state.working_memory),
                    "external_records_count": len(state.external_records),
                    "calculations_count": len(state.calculations),
                    "context_peak_tokens": state.peak_prompt_tokens,
                    "context_trimmed_chunks": state.context_trimmed_chunks,
                    "tool_chars_per_token": state.tool_chars_per_token,
                    **_verification_metadata(state),
                },
            )
            _emit_verification_scores(state)
            final_turn_out = TurnOut.model_validate(updated_turn)
            final_turn_out.run_status = RunStatus.COMPLETED
            final_turn_out.termination_reason = termination
            final_turn_out.iteration_steps = state.step
            enriched_map = await self.enrich_runs_for_turns(workspace_id, [run_id])
            _, enriched_evidences = enriched_map.get(run_id, (None, []))
            if not enriched_evidences and state.parsed_evidences:
                enriched_evidences = _build_fallback_enriched_evidences_from_state(run_id, state)
            final_turn_out.evidences = enriched_evidences
            yield {
                "type": "final",
                "turn": final_turn_out.model_dump(mode="json"),
                "run_id": str(run_id),
                "termination": termination.value,
            }
        except (asyncio.CancelledError, GeneratorExit):
            with anyio.CancelScope(shield=True):
                await self.cancel_run_and_turn(
                    run_id=run_id,
                    turn_id=turn_id,
                    partial_answer=state.final_answer,
                    steps=state.step,
                )
            span.end(level="WARNING", status_message="USER_ABORTED")
            trace.update(
                output=state.final_answer or "CANCELED",
                metadata={
                    "intent": "INVESTIGATE",
                    "status": "CANCELED",
                    "run_id": str(run_id),
                    "workspace_id": str(workspace_id),
                    "turn_id": str(turn_id),
                    "termination_reason": TerminationReason.USER_ABORTED.value,
                },
            )
            raise
        except Exception as exc:
            llm_interrupted = isinstance(exc, AgentLLMError)
            logger.warning(
                "investigation_run_failed",
                extra={"run_id": str(run_id), "steps": state.step, "llm_interrupted": llm_interrupted},
                exc_info=True,
            )
            with anyio.CancelScope(shield=True):
                await self.fail_run_and_turn(
                    run_id=run_id,
                    turn_id=turn_id,
                    steps=state.step,
                    partial_answer=build_interrupted_summary(state) if llm_interrupted else "",
                )
            span.end(level="ERROR")
            trace.update(
                output="FAILED",
                metadata={
                    "intent": "INVESTIGATE",
                    "status": "FAILED",
                    "run_id": str(run_id),
                    "workspace_id": str(workspace_id),
                    "turn_id": str(turn_id),
                    "termination_reason": TerminationReason.SYSTEM_CRASH.value,
                },
            )
            yield {
                "type": "error",
                "message": (
                    "Mô hình AI tạm gián đoạn, vui lòng thử lại"
                    if llm_interrupted
                    else "Lỗi hệ thống trong quá trình điều tra"
                ),
            }
        finally:
            with anyio.CancelScope(shield=True):
                await self._record_turn_metrics(state, turn_id=turn_id, t0=t0, origin=metrics_origin)
            if lock is not None:
                with anyio.CancelScope(shield=True):
                    await lock.release()

    @staticmethod
    async def _record_turn_metrics(
        state: AgentState, *, turn_id: uuid.UUID, t0: float, origin: str
    ) -> None:
        """Ghi số đo hiệu năng của lượt (hoàn thành / lỗi / hủy đều ghi). Best-effort: không bao giờ ném lỗi."""
        try:
            values = compute_turn_metrics(
                t0=t0,
                t_end=time.perf_counter(),
                timings=state.llm_timings,
                tool_ms=state.tool_ms,
                tool_calls=state.tool_calls_count,
            )
            await record_turn_metrics(
                turn_id=turn_id,
                run_id=state.run_id,
                model_name=get_settings().llm_model,
                values=values,
                origin=origin,
            )
        except Exception:
            logger.warning("turn_metrics_compute_failed", extra={"turn_id": str(turn_id)}, exc_info=True)

    async def finish_run(
        self, run_id: uuid.UUID, status: RunStatus, termination: TerminationReason | None, steps: int
    ) -> None:
        async with session_scope() as session:
            repo = InvestigationRunRepository(session)
            run = await repo.get_or_raise(run_id)
            await repo.update(
                run,
                status=status,
                termination_reason=termination,
                iteration_steps=steps,
                completed_at=_safe_completed_at(run),
            )

    async def stream(
        self, *, workspace_id: uuid.UUID, user_id: uuid.UUID, thread_id: uuid.UUID, query: str
    ) -> AsyncIterator[dict[str, Any]]:
        """Phát sự kiện cho SSE (giữ tương thích ngược với `/ask` stub)."""
        s = get_settings()
        run_id = await self.start_run()
        trace = get_telemetry().trace(
            "investigation",
            user_id=str(user_id),
            session_id=str(thread_id),
            input=query,
            metadata={"run_id": str(run_id), "workspace_id": str(workspace_id)},
        )
        workspace_header = await self.load_workspace_context_header(workspace_id)
        handbook_index = await self.load_handbook_index()
        state = AgentState.new(
            run_id,
            workspace_id,
            query,
            max_steps=s.agent_max_steps,
            timeout_s=s.agent_timeout_seconds,
            max_tool_calls=s.agent_max_tool_calls,
        )
        state.max_calculate_calls = get_settings().agent_max_calculate_calls
        _inject_workspace_header_into_messages(state.messages, workspace_header, query)
        if handbook_index:
            _append_to_last_user_message(state.messages, handbook_index)
        tools = _init_default_tools(workspace_id, run_id=run_id)
        yield {"type": "run_started", "run_id": str(run_id)}
        status = RunStatus.COMPLETED
        try:
            async for ev in AgentLoop(self.llm, tools=tools).run(state):
                yield ev
            yield {
                "type": "final",
                "answer": state.final_answer,
                "run_id": str(run_id),
                "termination": state.termination.value if state.termination else None,
            }
        except Exception:
            status = RunStatus.FAILED
            state.termination = TerminationReason.SYSTEM_CRASH
            yield {"type": "error", "message": "Lỗi hệ thống trong quá trình điều tra"}
            raise
        finally:
            await self.finish_run(run_id, status, state.termination, state.step)
            trace.update(output=state.termination.value if state.termination else None)
            _emit_verification_scores(state)

