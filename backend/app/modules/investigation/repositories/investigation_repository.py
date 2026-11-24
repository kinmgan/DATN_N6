from __future__ import annotations

import inspect
import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.infrastructure.base_repository import BaseRepository
from app.modules.investigation.models import Citation, CitationReference, Evidence, InvestigationRun


class InvestigationRunRepository(BaseRepository[InvestigationRun]):
    model = InvestigationRun

    async def map_by_ids(
        self, run_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, InvestigationRun]:
        if not run_ids:
            return {}
        unique_ids = list(dict.fromkeys(run_ids))
        rows = await self.list(
            where=[InvestigationRun.run_id.in_(unique_ids)],
            limit=len(unique_ids),
        )
        return {r.run_id: r for r in rows}


class EvidenceRepository(BaseRepository[Evidence]):
    model = Evidence

    async def list_by_run_with_citations(self, run_id: uuid.UUID) -> list[Evidence]:
        """Bằng chứng + trích dẫn + nguồn (nạp sẵn, vì quan hệ đặt lazy='raise')."""
        stmt = (
            select(Evidence)
            .where(Evidence.run_id == run_id)
            .options(selectinload(Evidence.citations).selectinload(Citation.reference))
        )
        scalars_res = await self.session.scalars(stmt)
        if scalars_res is None:
            return []
        rows = scalars_res.all()
        if inspect.isawaitable(rows):
            rows = await rows
        return list(rows) if isinstance(rows, Sequence) else []

    async def list_by_run_ids_with_citations(
        self, run_ids: Sequence[uuid.UUID]
    ) -> list[Evidence]:
        """Batch load bằng chứng + trích dẫn + nguồn cho danh sách `run_ids` (chống N+1 query)."""
        if not run_ids:
            return []
        unique_ids = list(dict.fromkeys(run_ids))
        stmt = (
            select(Evidence)
            .where(Evidence.run_id.in_(unique_ids))
            .options(selectinload(Evidence.citations).selectinload(Citation.reference))
        )
        scalars_res = await self.session.scalars(stmt)
        if scalars_res is None:
            return []
        rows = scalars_res.all()
        if inspect.isawaitable(rows):
            rows = await rows
        return list(rows) if isinstance(rows, Sequence) else []


class CitationRepository(BaseRepository[Citation]):
    model = Citation


class CitationReferenceRepository(BaseRepository[CitationReference]):
    model = CitationReference
