"""Nạp tài liệu DHC từ DATA/DHC vào workspace DHC mà KHÔNG cần Cloudflare R2 (G1.1, evaluation v2).

Lý do: pipeline chuẩn (`make publish-r2` -> `sync_dms`) cần R2 Write Key của Maintainer và ghi lên bucket
dùng chung. Script này dùng lại đúng dịch vụ có sẵn của backend (`ContentService.store_file` khử trùng
theo SHA-256, lưu MinIO, enqueue job ingest) để đưa tài liệu vào `source_documents` với `doc_title` /
`document_type` ĐÚNG theo bảng cố định bên dưới (thay vì `infer_document_meta` suy luận sai).

Không sửa backend/app/**, không đụng auth. Idempotent: chạy lại không tạo trùng.
Tài liệu cũ (đã có source_documents cùng source_url) được giữ nguyên tiêu đề.

Chạy (từ thư mục backend, cần Postgres + MinIO + Redis; worker để ingest):
    .venv/Scripts/python.exe ../evals/tools/load_dhc_local.py [--dry-run]
"""

from __future__ import annotations

import argparse
import asyncio
import mimetypes
import sys
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import select  # noqa: E402

from app.infrastructure.database import dispose_engine, session_scope  # noqa: E402
from app.infrastructure.external.dms.client import make_r2_uri  # noqa: E402
from app.modules import registry  # noqa: E402, F401
from app.modules.knowledge.services.content_service import ContentService  # noqa: E402
from app.modules.workspace.models.source_document import SourceDocument  # noqa: E402

APPLICATION_ID = uuid.UUID("a0000002-0002-4002-8002-000000000002")
WORKSPACE_ID = uuid.UUID("273b911a-d786-4ed9-b490-c6d3c2038256")
R2_BUCKET = "dms-docs"
DATA_DIR = REPO_ROOT / "DATA" / "DHC"

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# (đường dẫn tương đối trong DATA/DHC, doc_title, document_type) - chỉ 6 tài liệu MỚI.
NEW_DOCS: list[tuple[str, str, str]] = [
    (
        "01_financial_statements/FY0.5-2026/DHC_Baocaotaichinh_6T_2026_Soatxet_Congtyme.pdf",
        "Báo cáo tài chính riêng 6 tháng 2026 (soát xét) - DHC",
        "báo cáo tài chính",
    ),
    (
        "nghi quyet vay von/20250429_20250429___dhc___nq_16_ve_viec_vay_von_bidv.pdf",
        "Nghị quyết HĐQT số 16/NQ-HĐQT về vay vốn BIDV - DHC",
        "nghị quyết HĐQT",
    ),
    (
        "nghi quyet vay von/20251015___dhc___nq_41_ve_viec_vay_von_vcb_tien_giang.pdf",
        "Nghị quyết HĐQT số 41/NQ-HĐQT về vay vốn Vietcombank Tiền Giang - DHC",
        "nghị quyết HĐQT",
    ),
    (
        "nghi quyet vay von/20260526___dhc___nq_27_vay_von_vietinbank_ben_tre.pdf",
        "Nghị quyết HĐQT số 27/NQ-HĐQT về vay vốn VietinBank Bến Tre - DHC",
        "nghị quyết HĐQT",
    ),
    (
        "nghi quyet vay von/DHCD2026.pdf",
        "Tài liệu ĐHĐCĐ thường niên 2026 - DHC",
        "tài liệu ĐHĐCĐ",
    ),
    (
        "phuong an su dung von/DHC_Giay_de_nghi_vay_von_kiem_phuong_an_VietinBank_BenTre_092026.docx",
        "Giấy đề nghị vay vốn kiêm phương án trả nợ - VietinBank Bến Tre 09/2026 - DHC",
        "phương án vay vốn",
    ),
]

FORBIDDEN_SUFFIX = "provenance.json"


def _r2_key(rel: str) -> str:
    return f"DHC/{rel}".replace("\\", "/")


async def main(dry_run: bool) -> None:
    try:
        new_content_ids: list[uuid.UUID] = []
        async with session_scope() as session:
            svc = ContentService(session)
            existing = {
                d.source_url: d
                for d in (
                    await session.scalars(
                        select(SourceDocument).where(SourceDocument.application_id == APPLICATION_ID)
                    )
                ).all()
            }
            for rel, title, doc_type in NEW_DOCS:
                if rel.endswith(FORBIDDEN_SUFFIX):
                    raise RuntimeError("Không được nạp file provenance (là đáp án).")
                path = DATA_DIR / rel
                if not path.is_file():
                    raise FileNotFoundError(path)
                url = make_r2_uri(R2_BUCKET, _r2_key(rel))
                if url in existing:
                    print(f"[BO QUA] đã có source_document: {title}")
                    continue
                if dry_run:
                    print(f"[DRY] sẽ nạp: {title} <- {rel}")
                    continue
                mime = DOCX_MIME if path.suffix.lower() == ".docx" else (
                    mimetypes.guess_type(path.name)[0] or "application/pdf"
                )
                content, created = await svc.store_file(path.read_bytes(), mime, filename=path.name)
                sd = SourceDocument(
                    application_id=APPLICATION_ID,
                    workspace_id=WORKSPACE_ID,
                    content_id=content.content_id,
                    doc_title=title[:500],
                    document_type=doc_type,
                    source_url=url,
                )
                session.add(sd)
                await session.flush()
                if created or content.status.value != "INDEXED":
                    new_content_ids.append(content.content_id)
                print(f"[NẠP] {title} content_id={content.content_id} created={created}")
        # session_scope đã commit; giờ mới enqueue ingest để worker thấy bản ghi.
        if new_content_ids:
            async with session_scope() as session:
                svc = ContentService(session)
                for cid in new_content_ids:
                    await svc.enqueue_ingest(cid)
                    print(f"[ENQUEUE] ingest {cid}")
    finally:
        await dispose_engine()


async def enqueue_pending() -> None:
    from app.core.enums import DocumentProcessingStatus
    from app.modules.knowledge.models import DocumentContent

    try:
        async with session_scope() as session:
            rows = (
                await session.execute(
                    select(DocumentContent.content_id)
                    .join(SourceDocument, SourceDocument.content_id == DocumentContent.content_id)
                    .where(
                        SourceDocument.workspace_id == WORKSPACE_ID,
                        DocumentContent.status == DocumentProcessingStatus.PENDING,
                    )
                )
            ).all()
            svc = ContentService(session)
            for (cid,) in rows:
                await svc.enqueue_ingest(cid, force=True)
                print(f"[ENQUEUE] {cid}")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--enqueue-pending", action="store_true", help="Chỉ enqueue lại ingest cho mọi content PENDING của workspace DHC (OCR cần máy đủ mạnh/GPU).")
    a = ap.parse_args()
    asyncio.run(enqueue_pending() if a.enqueue_pending else main(a.dry_run))
