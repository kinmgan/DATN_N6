from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.api.schemas import ORMModel
from app.core.enums import RunStatus, TerminationReason


class AskRequest(BaseModel):
    """Câu hỏi của chuyên viên trong một thread."""

    query: str


class CitationReferenceOut(ORMModel):
    source_id: uuid.UUID
    citation_id: uuid.UUID
    document_chunk_id: uuid.UUID | None
    external_query_record_id: uuid.UUID | None


class CitationOut(ORMModel):
    citation_id: uuid.UUID
    evidence_id: uuid.UUID
    quote_snippet: str
    reference: CitationReferenceOut | None = None


class EvidenceOut(ORMModel):
    evidence_id: uuid.UUID
    run_id: uuid.UUID
    extracted_content: str
    reasoning_notes: str | None
    confidence_score: float | None
    citations: list[CitationOut] = []


class InvestigationRunOut(ORMModel):
    run_id: uuid.UUID
    status: RunStatus
    iteration_steps: int
    created_at: datetime
    completed_at: datetime | None
    termination_reason: TerminationReason | None
    model_name: str | None
    model_params: Any | None
