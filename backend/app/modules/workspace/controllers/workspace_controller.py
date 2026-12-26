from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_analyst, require_workspace_access
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.workspace.dtos.workspace import (
    WorkspaceDocumentChunksOut,
    WorkspaceDocumentListResponse,
    WorkspaceDocumentOcrPageResponse,
    WorkspaceDocumentSearchResponse,
    WorkspaceOut,
)
from app.modules.workspace.models import Workspace
from app.modules.workspace.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspace"])


@router.get("", response_model=list[WorkspaceOut])
async def list_my_workspaces(
    user: User = Depends(require_analyst),
    session: AsyncSession = Depends(get_session),
):
    return await WorkspaceService(session).list_for_user(user)


@router.get("/{workspace_id}", response_model=WorkspaceOut)
async def get_workspace(ws: Workspace = Depends(require_workspace_access)):
    """Lấy thông tin chi tiết một Workspace (kiểm tra quyền truy cập theo NFR-002)."""
    return ws


@router.get("/{workspace_id}/documents", response_model=WorkspaceDocumentListResponse)
async def list_workspace_documents(
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await WorkspaceService(session).list_workspace_documents(ws)


@router.get("/{workspace_id}/documents/search", response_model=WorkspaceDocumentSearchResponse)
async def search_workspace_documents(
    q: str = Query(..., min_length=1, max_length=500),
    scope: Literal["all", "workspace", "knowledge"] = Query(default="all"),
    doc_id: uuid.UUID | None = Query(default=None),
    top_k: int = Query(default=10, ge=1, le=20),
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await WorkspaceService(session).search_workspace_documents(
        ws, query=q, scope=scope, doc_id=doc_id, top_k=top_k
    )


@router.get("/{workspace_id}/documents/{content_id}/chunks", response_model=WorkspaceDocumentChunksOut)
async def get_workspace_document_chunks(
    content_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await WorkspaceService(session).get_workspace_document_chunks(ws, content_id)


@router.get("/{workspace_id}/documents/{content_id}/ocr", response_model=WorkspaceDocumentOcrPageResponse)
async def get_workspace_document_ocr_page(
    content_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    return await WorkspaceService(session).get_workspace_document_ocr_page(ws, content_id, page=page)


@router.get("/{workspace_id}/documents/{content_id}/file")
async def get_workspace_document_file(
    content_id: uuid.UUID,
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    file_bytes, mime_type, filename = await WorkspaceService(session).get_workspace_document_raw_file(
        ws, content_id
    )
    return Response(
        content=file_bytes,
        media_type=mime_type,
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/{workspace_id}/documents/{content_id}/pages/{page_number}/render")
async def render_workspace_document_page(
    content_id: uuid.UUID,
    page_number: int = Path(..., ge=1),
    dpi: int = Query(default=150, ge=72, le=240),
    fmt: Literal["png", "jpeg"] = Query(default="png"),
    ws: Workspace = Depends(require_workspace_access),
    session: AsyncSession = Depends(get_session),
):
    img_bytes, page_w, page_h, total_pages = await WorkspaceService(
        session
    ).render_workspace_document_page_png(
        ws, content_id, page_number=page_number, dpi=dpi, fmt=fmt
    )
    return Response(
        content=img_bytes,
        media_type="image/jpeg" if fmt == "jpeg" else "image/png",
        headers={
            "X-Page-Width": str(round(page_w, 2)),
            "X-Page-Height": str(round(page_h, 2)),
            "X-Total-Pages": str(total_pages),
            "Cache-Control": "private, max-age=300",
        },
    )

