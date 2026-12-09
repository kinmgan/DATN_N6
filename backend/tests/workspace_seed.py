"""Dữ liệu nền dùng chung cho test workspace: admin, analyst, hồ sơ vay và workspace."""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.core.enums import AssignmentStatus, UserRole, WorkspaceStatus
from app.core.security import hash_password
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace, WorkspaceAssignment


class Env:
    """Admin, analyst và workspace (mặc định READY, có phân công)."""

    def __init__(self):
        self.admin_id: uuid.UUID
        self.analyst_id: uuid.UUID
        self.ws_id: uuid.UUID


def _user(role: UserRole, name: str) -> User:
    return User(
        username=name,
        email=f"{name}@b.vn",
        password_hash=hash_password("Passw0rd123"),
        role=role,
        is_active=True,
    )


async def _seed(
    session,
    *,
    with_assignment=True,
    ws_status=WorkspaceStatus.READY,
    assignment_status=AssignmentStatus.ASSIGNED,
) -> Env:
    env = Env()
    tag = uuid.uuid4().hex[:6]
    admin, analyst = _user(UserRole.ADMIN, f"ad{tag}"), _user(UserRole.ANALYST, f"an{tag}")
    company = Company(company_name="C", tax_code=uuid.uuid4().hex[:10], cif_code=uuid.uuid4().hex[:9])
    session.add_all([admin, analyst, company])
    await session.flush()
    app = CreditApplication(
        company_id=company.company_id, requested_amount=Decimal("1"), loan_term_months=1, facility_type="Vay"
    )
    session.add(app)
    await session.flush()
    ws = Workspace(credit_application_id=app.application_id, title="w", status=ws_status)
    session.add(ws)
    await session.flush()
    if with_assignment:
        session.add(
            WorkspaceAssignment(
                workspace_id=ws.workspace_id,
                admin_id=admin.user_id,
                analyst_id=analyst.user_id,
                status=assignment_status,
            )
        )
    env.admin_id, env.analyst_id, env.ws_id = admin.user_id, analyst.user_id, ws.workspace_id
    await session.commit()
    return env
