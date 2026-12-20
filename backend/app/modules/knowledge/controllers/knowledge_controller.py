"""Controller CRUD Kho tri thức (Danh mục, Tài liệu, Phiên bản, Upload & Tìm kiếm)."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.enums import DocumentProcessingStatus
from app.core.exceptions import BadRequestError
from app.infrastructure.database import get_session
from app.modules.identity.models import User
from app.modules.knowledge.dtos.knowledge import (
    DocumentContentOut,
    KnowledgeCategoryCreateRequest,
    KnowledgeCategoryListResponse,
    KnowledgeCategoryOut,
    KnowledgeCategoryUpdateRequest,
    KnowledgeCategoryWithCountOut,
    KnowledgeDocumentDetailOut,
    KnowledgeDocumentListItemOut,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentOut,
    KnowledgeDocumentUpdateRequest,
    KnowledgeSearchHitOut,
    KnowledgeSearchResponse,
    KnowledgeVersionDetailOut,
    KnowledgeVersionUpdateRequest,
)
from app.modules.knowledge.models import DocumentContent, KnowledgeDocumentVersion
from app.modules.knowledge.services.knowledge_service import MAX_UPLOAD_BYTES, KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

_READ_CHUNK_BYTES = 1024 * 1024


async def _read_upload_limited(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Đọc tệp upload theo từng khối, dừng ngay khi vượt giới hạn (không nạp cả tệp lớn vào RAM)."""
    buf = bytearray()
    while chunk := await file.read(_READ_CHUNK_BYTES):
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise BadRequestError(f"Kích thước tệp vượt quá giới hạn {max_bytes // (1024 * 1024)} MB.")
    return bytes(buf)


def _svc(session: AsyncSession = Depends(get_session)) -> KnowledgeService:
    return KnowledgeService(session)


def _to_version_detail(ver: KnowledgeDocumentVersion, content: DocumentContent) -> KnowledgeVersionDetailOut:
    return KnowledgeVersionDetailOut(
        version_id=ver.version_id,
        knowledge_document_id=ver.knowledge_document_id,
        content_id=ver.content_id,
        version_number=ver.version_number,
        title=ver.title,
        effective_date=ver.effective_date,
        expiry_date=ver.expiry_date,
        updated_at=ver.updated_at,
        content=DocumentContentOut.model_validate(content),
    )


# ── Danh mục (Categories) ─────────────────────────────────────────────────────


@router.get("/categories", response_model=KnowledgeCategoryListResponse)
async def list_categories(
    search: str | None = Query(None, description="Tìm theo tên danh mục"),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user: User = Depends(get_current_user),
    svc: KnowledgeService = Depends(_svc),
):
    rows, total = await svc.list_categories(search=search, offset=offset, limit=limit)
    items = [
        KnowledgeCategoryWithCountOut(
            knowledge_category_id=cat.knowledge_category_id,
            title=cat.title,
            created_at=cat.created_at,
            document_count=doc_count,
        )
        for cat, doc_count in rows
    ]
    return KnowledgeCategoryListResponse(items=items, total=total, offset=offset, limit=limit)


@router.post("/categories", response_model=KnowledgeCategoryOut, status_code=201)
async def create_category(
    body: KnowledgeCategoryCreateRequest,
    _admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    return await svc.create_category(body.title)


@router.patch("/categories/{category_id}", response_model=KnowledgeCategoryOut)
async def update_category(
    category_id: uuid.UUID,
    body: KnowledgeCategoryUpdateRequest,
    _admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    return await svc.update_category(category_id, body.title)


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(
    category_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    await svc.delete_category(category_id)
    return Response(status_code=204)


# ── Tài liệu & Phiên bản (Documents & Versions) ───────────────────────────────


@router.get("/documents", response_model=KnowledgeDocumentListResponse)
async def list_documents(
    category_id: uuid.UUID | None = Query(None, description="Lọc theo danh mục"),
    status: DocumentProcessingStatus | None = Query(None, description="Lọc theo trạng thái xử lý"),
    search: str | None = Query(None, description="Tìm theo tiêu đề phiên bản mới nhất"),
    active_only: bool = Query(False, description="Chỉ lấy tài liệu đang trong thời hạn hiệu lực"),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _user: User = Depends(get_current_user),
    svc: KnowledgeService = Depends(_svc),
):
    rows, total = await svc.list_documents(
        category_id=category_id,
        status=status,
        search=search,
        active_only=active_only,
        offset=offset,
        limit=limit,
    )
    items = [
        KnowledgeDocumentListItemOut(
            doc_id=row.document.doc_id,
            knowledge_category_id=row.document.knowledge_category_id,
            category_title=row.category_title,
            latest_version=(
                _to_version_detail(row.latest_version, row.latest_content)
                if row.latest_version is not None and row.latest_content is not None
                else None
            ),
            version_count=row.version_count,
        )
        for row in rows
    ]
    return KnowledgeDocumentListResponse(items=items, total=total, offset=offset, limit=limit)


@router.get("/documents/{doc_id}", response_model=KnowledgeDocumentDetailOut)
async def get_document_detail(
    doc_id: uuid.UUID,
    _user: User = Depends(get_current_user),
    svc: KnowledgeService = Depends(_svc),
):
    doc, cat, ver_pairs = await svc.get_document_detail(doc_id)
    return KnowledgeDocumentDetailOut(
        doc_id=doc.doc_id,
        knowledge_category_id=doc.knowledge_category_id,
        category_title=cat.title,
        versions=[_to_version_detail(ver, content) for ver, content in ver_pairs],
    )


@router.post("/documents", response_model=KnowledgeDocumentDetailOut, status_code=201)
async def create_document(
    knowledge_category_id: uuid.UUID = Form(...),
    title: str = Form(..., min_length=1, max_length=500),
    effective_date: date | None = Form(None),
    expiry_date: date | None = Form(None),
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    svc = KnowledgeService(session)
    data = await _read_upload_limited(file)
    doc, ver, content, _created_content = await svc.create_document_with_upload(
        knowledge_category_id=knowledge_category_id,
        title=title,
        data=data,
        mime_type=file.content_type,
        filename=file.filename,
        effective_date=effective_date,
        expiry_date=expiry_date,
        updated_by=admin.user_id,
    )
    cat = await svc.categories.get_or_raise(knowledge_category_id)
    await session.commit()
    await svc.dispatch_pending_ingests()

    return KnowledgeDocumentDetailOut(
        doc_id=doc.doc_id,
        knowledge_category_id=doc.knowledge_category_id,
        category_title=cat.title,
        versions=[_to_version_detail(ver, content)],
    )


@router.patch("/documents/{doc_id}", response_model=KnowledgeDocumentOut)
async def update_document(
    doc_id: uuid.UUID,
    body: KnowledgeDocumentUpdateRequest,
    _admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    return await svc.update_document(doc_id, knowledge_category_id=body.knowledge_category_id)


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(
    doc_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    await svc.delete_document(doc_id)
    return Response(status_code=204)


@router.post("/documents/{doc_id}/versions", response_model=KnowledgeVersionDetailOut, status_code=201)
async def upload_new_version(
    doc_id: uuid.UUID,
    title: str = Form(..., min_length=1, max_length=500),
    effective_date: date | None = Form(None),
    expiry_date: date | None = Form(None),
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    svc = KnowledgeService(session)
    data = await _read_upload_limited(file)
    ver, content, _created_content = await svc.upload_new_version(
        doc_id,
        title=title,
        data=data,
        mime_type=file.content_type,
        filename=file.filename,
        effective_date=effective_date,
        expiry_date=expiry_date,
        updated_by=admin.user_id,
    )
    await session.commit()
    await svc.dispatch_pending_ingests()
    return _to_version_detail(ver, content)


@router.patch("/versions/{version_id}", response_model=KnowledgeVersionDetailOut)
async def update_version(
    version_id: uuid.UUID,
    body: KnowledgeVersionUpdateRequest,
    admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    ver, content = await svc.update_version(
        version_id,
        title=body.title,
        effective_date=body.effective_date,
        expiry_date=body.expiry_date,
        fields_set=body.model_fields_set,
        updated_by=admin.user_id,
    )
    return _to_version_detail(ver, content)


@router.delete("/versions/{version_id}", status_code=204)
async def delete_version(
    version_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    svc: KnowledgeService = Depends(_svc),
):
    await svc.delete_version(version_id)
    return Response(status_code=204)


@router.post("/versions/{version_id}/retry-ingest", response_model=DocumentContentOut)
async def retry_ingest_version(
    version_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    svc = KnowledgeService(session)
    content = await svc.prepare_retry_ingest(version_id)
    await session.commit()
    await svc.dispatch_pending_ingests()
    return DocumentContentOut.model_validate(content)


# ── Tìm kiếm ngữ nghĩa (Semantic Search) ──────────────────────────────────────


@router.get("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    q: str = Query(..., min_length=1, description="Nội dung cần tìm kiếm"),
    category_id: uuid.UUID | None = Query(None, description="Giới hạn trong danh mục"),
    active_only: bool = Query(True, description="Chỉ tìm trong các phiên bản đang hiệu lực"),
    top_k: int = Query(8, ge=1, le=30),
    _user: User = Depends(get_current_user),
    svc: KnowledgeService = Depends(_svc),
):
    results = await svc.search_knowledge(
        q, category_id=category_id, active_only=active_only, top_k=top_k
    )
    items = [
        KnowledgeSearchHitOut(
            chunk_id=hit.chunk.chunk_id,
            content_id=hit.chunk.content_id,
            doc_id=ver.knowledge_document_id if ver else None,
            version_id=ver.version_id if ver else None,
            document_title=ver.title if ver else None,
            chunk_text=hit.chunk.chunk_text,
            page_number=hit.chunk.page_number,
            distance=hit.distance,
        )
        for hit, ver in results
    ]
    return KnowledgeSearchResponse(query=q, items=items)
