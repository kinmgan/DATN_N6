from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, String, cast, func, or_, select

from app.core.enums import ApplicationStatus, AssignmentStatus
from app.infrastructure.base_repository import BaseRepository
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.knowledge.models import DocumentContent
from app.modules.workspace.models import SourceDocument, Workspace, WorkspaceAssignment


class CompanyRepository(BaseRepository[Company]):
    model = Company

    async def get_by_tax_code(self, tax_code: str) -> Company | None:
        return await self.session.scalar(select(Company).where(Company.tax_code == tax_code))

    async def get_by_cif(self, cif_code: str) -> Company | None:
        return await self.session.scalar(select(Company).where(Company.cif_code == cif_code))


class CreditApplicationRepository(BaseRepository[CreditApplication]):
    model = CreditApplication

    async def find_all_credit_application(
        self,
        *,
        search: str | None = None,
        status: ApplicationStatus | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[tuple[CreditApplication, Company, Workspace | None, User | None]], int]:
        
        filters: list[ColumnElement[bool]] = []
        if search:
            s = search.strip()
            clean_s = s.replace("APP_", "").replace("app_", "").strip()
            term = f"%{s}%"
            clean_term = f"%{clean_s}%" if clean_s else term
            filters.append(
                or_(
                    Company.company_name.ilike(term),
                    Company.tax_code.ilike(term),
                    cast(CreditApplication.application_id, String).ilike(clean_term),
                )
            )
        if status:
            filters.append(CreditApplication.status == status)

        count_stmt = (
            select(func.count(CreditApplication.application_id))
            .select_from(CreditApplication)
            .join(Company, CreditApplication.company_id == Company.company_id)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(await self.session.scalar(count_stmt) or 0)

        stmt = (
            select(CreditApplication, Company, Workspace)
            .join(Company, CreditApplication.company_id == Company.company_id)
            .outerjoin(Workspace, Workspace.credit_application_id == CreditApplication.application_id)
        )
        if filters:
            stmt = stmt.where(*filters)

        stmt = stmt.order_by(CreditApplication.onboard_at.desc()).offset(offset).limit(limit)
        rows = (await self.session.execute(stmt)).all()

        results: list[tuple[CreditApplication, Company, Workspace | None, User | None]] = []
        workspace_ids = [ws.workspace_id for _, _, ws in rows if ws is not None]

        assignments_map: dict[uuid.UUID, User] = {}
        if workspace_ids:
            wa_stmt = (
                select(WorkspaceAssignment.workspace_id, User)
                .join(User, WorkspaceAssignment.analyst_id == User.user_id)
                .where(
                    WorkspaceAssignment.workspace_id.in_(workspace_ids),
                    WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
                )
            )
            for ws_id, analyst_user in (await self.session.execute(wa_stmt)).all():
                assignments_map[ws_id] = analyst_user

        for app, comp, ws in rows:
            analyst = assignments_map.get(ws.workspace_id) if ws else None
            results.append((app, comp, ws, analyst))

        return results, total

    async def find_by_id(
        self, application_id: uuid.UUID
    ) -> tuple[CreditApplication, Company, Workspace | None, User | None, int] | None:
        
        stmt = (
            select(CreditApplication, Company, Workspace)
            .join(Company, CreditApplication.company_id == Company.company_id)
            .outerjoin(Workspace, Workspace.credit_application_id == CreditApplication.application_id)
            .where(CreditApplication.application_id == application_id)
        )
        row = (await self.session.execute(stmt)).first()
        if not row:
            return None
        app, comp, ws = row

        analyst: User | None = None
        if ws:
            wa_stmt = (
                select(User)
                .join(WorkspaceAssignment, WorkspaceAssignment.analyst_id == User.user_id)
                .where(
                    WorkspaceAssignment.workspace_id == ws.workspace_id,
                    WorkspaceAssignment.status == AssignmentStatus.ASSIGNED,
                )
            )
            analyst = await self.session.scalar(wa_stmt)

        doc_count_stmt = (
            select(func.count(SourceDocument.doc_id))
            .where(SourceDocument.application_id == application_id)
        )
        doc_count = int(await self.session.scalar(doc_count_stmt) or 0)

        return app, comp, ws, analyst, doc_count

    async def get_documents_by_applications(
        self, application_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, list[tuple[SourceDocument, DocumentContent | None]]]:
        if not application_ids:
            return {}
        stmt = (
            select(SourceDocument, DocumentContent)
            .outerjoin(DocumentContent, DocumentContent.content_id == SourceDocument.content_id)
            .where(SourceDocument.application_id.in_(application_ids))
            .order_by(SourceDocument.synced_at.asc(), SourceDocument.doc_title.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        grouped: dict[uuid.UUID, list[tuple[SourceDocument, DocumentContent | None]]] = {}
        for sdoc, dcontent in rows:
            grouped.setdefault(sdoc.application_id, []).append((sdoc, dcontent))
        return grouped

    async def save_credit_application(self, application: CreditApplication) -> CreditApplication:
        
        return await self.add(application, flush=True)

    # Giữ tương thích ngược với code hiện tại
    list_applications_with_details = find_all_credit_application
    get_application_detail = find_by_id
