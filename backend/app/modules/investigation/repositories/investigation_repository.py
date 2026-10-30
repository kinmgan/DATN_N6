from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.infrastructure.base_repository import BaseRepository
from app.modules.investigation.models import Citation, CitationReference, Evidence, InvestigationRun


class InvestigationRunRepository(BaseRepository[InvestigationRun]):
    model = InvestigationRun


class EvidenceRepository(BaseRepository[Evidence]):
    model = Evidence

    async def list_by_run_with_citations(self, run_id: uuid.UUID) -> list[Evidence]:
        """Bằng chứng + trích dẫn + nguồn (nạp sẵn, vì quan hệ đặt lazy='raise')."""
        stmt = (
            select(Evidence)
            .where(Evidence.run_id == run_id)
            .options(selectinload(Evidence.citations).selectinload(Citation.reference))
        )
        return list((await self.session.scalars(stmt)).all())


class CitationRepository(BaseRepository[Citation]):
    model = Citation


class CitationReferenceRepository(BaseRepository[CitationReference]):
    model = CitationReference
