"""`X-Total-Count` của `GET /threads` và `GET /bookmarks`: tổng số thật, không phụ thuộc trang đang lấy."""

from __future__ import annotations

from decimal import Decimal

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AssignmentStatus, TurnStatus, UserRole, WorkspaceStatus
from app.core.security import hash_password
from app.modules.conversation.models import Bookmark, ConversationThread, InteractionTurn
from app.modules.credit.models import Company, CreditApplication
from app.modules.identity.models import User
from app.modules.workspace.models import Workspace, WorkspaceAssignment

pytestmark = pytest.mark.integration


@pytest.fixture
async def client(session: AsyncSession):
    from app.run_api import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c


async def _seed(session: AsyncSession) -> tuple[Workspace, User]:
    admin = User(
        username="adm_pg", email="adm_pg@bank.vn", password_hash=hash_password("pw"), role=UserRole.ADMIN
    )
    analyst = User(
        username="a_pg", email="a_pg@bank.vn", password_hash=hash_password("pw"), role=UserRole.ANALYST
    )
    company = Company(
        company_name="Công ty Phân Trang",
        tax_code="0101234999",
        cif_code="CIF000999",
        legal_representative="Nguyễn Văn An",
        charter_capital=Decimal("1000000000"),
    )
    session.add_all([admin, analyst, company])
    await session.flush()
    application = CreditApplication(
        company_id=company.company_id,
        requested_amount=Decimal("1000000000"),
        loan_term_months=12,
        facility_type="Vay món",
    )
    session.add(application)
    await session.flush()
    workspace = Workspace(
        credit_application_id=application.application_id,
        title="Hồ sơ phân trang",
        status=WorkspaceStatus.READY,
    )
    session.add(workspace)
    await session.flush()
    session.add(
        WorkspaceAssignment(
            workspace_id=workspace.workspace_id,
            admin_id=admin.user_id,
            analyst_id=analyst.user_id,
            status=AssignmentStatus.ASSIGNED,
        )
    )
    await session.commit()
    return workspace, analyst


async def test_total_count_header_is_independent_of_page(client: httpx.AsyncClient, session: AsyncSession):
    workspace, analyst = await _seed(session)
    threads = [
        ConversationThread(
            workspace_id=workspace.workspace_id, title=f"Thread {i}"
        )
        for i in range(3)
    ]
    session.add_all(threads)
    await session.flush()
    turns = [
        InteractionTurn(
            thread_id=threads[0].thread_id,
            user_id=analyst.user_id,
            user_query=f"Câu {i}",
            status=TurnStatus.COMPLETED,
        )
        for i in range(2)
    ]
    session.add_all(turns)
    await session.flush()
    session.add_all([Bookmark(user_id=analyst.user_id, turn_id=t.turn_id) for t in turns])
    await session.commit()

    login = await client.post("/api/v1/auth/login", json={"username": "a_pg", "password": "pw"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    base = f"/api/v1/workspaces/{workspace.workspace_id}"

    for path, total in (("threads", 3), ("bookmarks", 2)):
        first = await client.get(f"{base}/{path}?offset=0&limit=1", headers=headers)
        assert first.status_code == 200, first.text
        assert len(first.json()) == 1
        assert first.headers["X-Total-Count"] == str(total)

        beyond = await client.get(f"{base}/{path}?offset={total}&limit=1", headers=headers)
        assert beyond.json() == []
        assert beyond.headers["X-Total-Count"] == str(total)

    # Trình duyệt chỉ đọc được header khi CORS có expose
    from app.core.config import get_settings

    origins = get_settings().cors_origins
    origin = origins.split(",")[0].strip() if isinstance(origins, str) else origins[0]
    cross = await client.get(f"{base}/threads", headers={**headers, "Origin": origin})
    assert "X-Total-Count" in cross.headers["access-control-expose-headers"]
