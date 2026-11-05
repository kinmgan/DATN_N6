from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# from app.api.deps import get_current_user, require_admin
from app.core.enums import ApplicationStatus, UserRole
from app.infrastructure.database import get_session
from app.modules.credit.dtos.credit import (
    CloseApplicationRequest,
    CreditApplicationDetailOut,
    CreditApplicationListResponse,
    ProcessApplicationRequest,
    ProcessResultOut,
)
from app.modules.credit.services.credit_service import CreditService
from app.modules.identity.models import User

router = APIRouter(prefix="/credit", tags=["credit"])


def _svc(session: AsyncSession = Depends(get_session)) -> CreditService:
    return CreditService(session)


async def _get_fallback_admin(session: AsyncSession) -> User:
    """Fallback admin user khi bỏ qua xác thực JWT trong môi trường chưa đăng nhập."""
    admin = await session.scalar(select(User).where(User.role == UserRole.ADMIN).limit(1))
    if admin is not None:
        return admin
    # Tạo dummy instance (không lưu vào DB) để có user_id và role ADMIN
    return User(
        user_id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
        username="admin",
        email="admin@local.dev",
        password_hash="",
        role=UserRole.ADMIN,
    )


# ── Step 2: getAllCreditApplication() ─────────────────────────────────────────

@router.get("/applications", response_model=CreditApplicationListResponse)
async def get_all_credit_application(
    search: str | None = Query(None, description="Tìm kiếm theo ID hồ sơ, tên công ty, mã số thuế"),
    status: ApplicationStatus | None = Query(None, description="Lọc theo trạng thái hồ sơ"),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    # _user: User = Depends(get_current_user),  # Bỏ qua xác thực JWT vì chưa có đăng nhập
    svc: CreditService = Depends(_svc),
):
    """Lấy danh sách hồ sơ vay (khớp Step 2: getAllCreditApplication())."""
    return await svc.get_all_credit_application(
        search=search,
        status=status,
        offset=offset,
        limit=limit,
    )


# ── Step 10: getApplicationDetails(applicationId) ─────────────────────────────

@router.get("/applications/{application_id}", response_model=CreditApplicationDetailOut)
async def get_application_details(
    application_id: uuid.UUID,
    # _user: User = Depends(get_current_user),  # Bỏ qua xác thực JWT vì chưa có đăng nhập
    svc: CreditService = Depends(_svc),
):
    """Lấy chi tiết hồ sơ vay (khớp Step 10: getApplicationDetails(applicationId))."""
    return await svc.get_application_details(application_id)


# ── Step 18: processApplication(application_id) ───────────────────────────────

@router.post("/applications/{application_id}/process", response_model=ProcessResultOut)
async def process_application(
    application_id: uuid.UUID,
    body: ProcessApplicationRequest | None = None,
    # admin: User = Depends(require_admin),  # Bỏ qua xác thực JWT vì chưa có đăng nhập
    session: AsyncSession = Depends(get_session),
    svc: CreditService = Depends(_svc),
):
    """Xử lý hồ sơ đề nghị cấp tín dụng:
    - Step 18 -> 19: processApplication(application_id)
    - Step 20 -> 26: WorkspaceService tạo workspace (CREATED), gán status IN_PROCESSING, lưu workspace
    - Step 28 -> 29: saveCreditApplication
    - Step 30: Trả về ProcessResult(applicationStatus, savedWorkspace)
    """
    analyst_id = body.analyst_id if body else None
    admin_user = await _get_fallback_admin(session)

    # Step 19 -> 27
    saved_workspace, app_status, app = await svc.process_application(
        application_id=application_id,
        admin_user=admin_user,
        analyst_id=analyst_id,
    )

    # Step 28: saveCreditApplication(application)
    await svc.applications.save_credit_application(app)
    await session.commit()

    analyst_name = None
    if analyst_id:
        analyst_user = await session.get(User, analyst_id)
        analyst_name = analyst_user.username if analyst_user else None

    # Step 30: Trả về processResult(applicationStatus, savedWorkspace)
    return ProcessResultOut(
        application_id=app.application_id,
        application_status=app_status,
        workspace_id=saved_workspace.workspace_id,
        workspace_status=saved_workspace.status,
        assigned_analyst_id=analyst_id,
        assigned_analyst_name=analyst_name,
        message="Khởi tạo Workspace thành công (CREATED). Tác vụ đã được đẩy sang Worker để bóc tách và đồng bộ tài liệu sang READY.",
    )


# ── Đóng hồ sơ & Đồng bộ LOS ──────────────────────────────────────────────────

@router.post("/applications/{application_id}/close", response_model=CreditApplicationDetailOut)
async def close_credit_application(
    application_id: uuid.UUID,
    body: CloseApplicationRequest | None = None,
    # admin: User = Depends(require_admin),  # Bỏ qua xác thực JWT vì chưa có đăng nhập
    session: AsyncSession = Depends(get_session),
    svc: CreditService = Depends(_svc),
):
    """Đóng hồ sơ vay: chuyển trạng thái sang CLOSED và khóa workspace."""
    admin_user = await _get_fallback_admin(session)
    reason = body.reason if body else None
    return await svc.close_application(
        application_id=application_id,
        admin_user=admin_user,
        reason=reason,
    )


@router.post("/applications/sync-los")
async def sync_los_applications(
    # admin: User = Depends(require_admin),  # Bỏ qua xác thực JWT vì chưa có đăng nhập
    svc: CreditService = Depends(_svc),
):
    """Admin yêu cầu đồng bộ thủ công hồ sơ vay từ hệ thống LOS."""
    synced = await svc.sync_los_applications()
    return {"synced": synced, "message": f"Đã đồng bộ {synced} hồ sơ mới từ LOS"}
