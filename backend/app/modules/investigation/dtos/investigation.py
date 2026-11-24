from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.api.schemas import ORMModel
from app.core.enums import RunStatus, TerminationReason

CitationSourceType = Literal["DOCUMENT_CHUNK", "EXTERNAL_RECORD"]


class AskRequest(BaseModel):
    """Câu hỏi của chuyên viên trong một thread."""

    query: str


class BoundingBoxOut(ORMModel):
    page: int | None = None
    x0: float
    y0: float
    x1: float
    y1: float
    page_width: float
    page_height: float
    type: str | None = None


class EnrichedCitationOut(ORMModel):
    citation_id: uuid.UUID
    evidence_id: uuid.UUID
    source_type: CitationSourceType
    quote_snippet: str
    # Trường cho DOCUMENT_CHUNK
    chunk_id: uuid.UUID | None = None
    content_id: uuid.UUID | None = None
    doc_id: uuid.UUID | None = None
    doc_title: str | None = None
    document_type: str | None = None
    source_scope: Literal["WORKSPACE", "KNOWLEDGE"] | None = None
    page_number: int | None = None
    paragraph_index: int | None = None
    bounding_boxes: list[dict[str, Any]] | None = None
    chunk_text: str | None = None
    # Trường cho EXTERNAL_RECORD
    external_query_record_id: uuid.UUID | None = None
    system_code: str | None = None
    system_name: str | None = None
    lookup_key: str | None = None
    queried_at: datetime | None = None
    start_date: date | None = None
    end_date: date | None = None
    response_status: str | None = None


class EnrichedEvidenceOut(ORMModel):
    evidence_id: uuid.UUID
    run_id: uuid.UUID
    extracted_content: str
    reasoning_notes: str | None = None
    confidence_score: float | None = None
    citations: list[EnrichedCitationOut] = Field(default_factory=list)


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
