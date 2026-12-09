"""Script bổ sung dữ liệu OCR theo trang (schema 1.1) và `ocr_summary` cho tài liệu cũ.

Chỉ chạy OCR, ghi file trang + manifest theo `processing_version` hiện hành và cập nhật
`document_contents.ocr_summary`. Tuyệt đối không sửa `document_chunks`, embedding hay trạng thái.

Cách chạy từ thư mục `backend/`:
    .\\.venv\\Scripts\\python.exe scripts/backfill_ocr_pages.py --all --dry-run
    .\\.venv\\Scripts\\python.exe scripts/backfill_ocr_pages.py --all --limit 10
    .\\.venv\\Scripts\\python.exe scripts/backfill_ocr_pages.py --content-id <UUID>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Cho phép chạy trực tiếp `python scripts/backfill_ocr_pages.py` từ `backend/`
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.enums import DocumentProcessingStatus  # noqa: E402
from app.infrastructure.database import get_session_factory  # noqa: E402
from app.infrastructure.document_processing import OcrEngine, get_ocr_engine  # noqa: E402
from app.infrastructure.storage import StorageClient, get_storage  # noqa: E402
from app.modules.knowledge.models import DocumentChunk, DocumentContent  # noqa: E402
from app.modules.knowledge.services.ingestion_service import (  # noqa: E402
    build_ocr_summary,
    ocr_manifest_key,
    write_ocr_pages,
)

logger = logging.getLogger("backfill_ocr_pages")

DRIFT_WARN_THRESHOLD = 0.05


@dataclass
class BackfillItemResult:
    content_id: uuid.UUID
    action: str  # "processed" | "would_process" | "skipped" | "failed"
    reason: str | None = None
    drift_ratio: float | None = None


@dataclass
class BackfillReport:
    processed: int = 0
    skipped: int = 0
    failed: int = 0
    drift_warnings: int = 0
    items: list[BackfillItemResult] = field(default_factory=list)


def _is_ocr_supported_mime(mime_type: str | None) -> bool:
    mime = (mime_type or "").split(";", 1)[0].strip().lower()
    return mime == "application/pdf" or mime.startswith("image/")


async def _has_v11_manifest(storage: StorageClient, content_id: uuid.UUID, version: int) -> bool:
    if version <= 0:
        return False
    key = ocr_manifest_key(content_id, version)
    if not await storage.exists(key):
        return False
    try:
        raw = await storage.get_object(key)
        data = json.loads(raw.decode("utf-8"))
        return data.get("schema_version") == "1.1"
    except Exception:
        return False


async def _current_chunks_char_count(session: AsyncSession, content_id: uuid.UUID) -> int:
    stmt = select(func.coalesce(func.sum(func.length(DocumentChunk.chunk_text)), 0)).where(
        DocumentChunk.content_id == content_id,
        DocumentChunk.is_current(),
    )
    total = await session.scalar(stmt)
    return int(total or 0)


def _raw_doc_char_count(raw_doc: dict[str, Any]) -> int:
    return sum(
        len(block.get("text", "") or "")
        for page in raw_doc.get("pages", [])
        for block in page.get("blocks", [])
    )


async def backfill_ocr_pages(
    session: AsyncSession,
    *,
    storage: StorageClient,
    ocr: OcrEngine | None = None,
    content_id: uuid.UUID | None = None,
    dry_run: bool = False,
    limit: int | None = None,
) -> BackfillReport:
    """Chạy bổ sung file trang OCR + `ocr_summary` cho tài liệu `INDEXED` chưa có manifest 1.1."""
    stmt = select(DocumentContent).where(DocumentContent.status == DocumentProcessingStatus.INDEXED)
    if content_id is not None:
        stmt = stmt.where(DocumentContent.content_id == content_id)
    stmt = stmt.order_by(DocumentContent.created_at.asc(), DocumentContent.content_id.asc())

    contents = list((await session.scalars(stmt)).all())
    report = BackfillReport()

    if content_id is not None and not contents:
        logger.warning("Không tìm thấy tài liệu INDEXED với content_id=%s", content_id)
        report.skipped += 1
        report.items.append(BackfillItemResult(content_id=content_id, action="skipped", reason="not_found_or_not_indexed"))
        return report

    ocr_engine = ocr
    targeted_count = 0

    for content in contents:
        if limit is not None and targeted_count >= limit:
            break

        if (content.raw_storage_uri or "").startswith("s3://seed/"):
            report.skipped += 1
            report.items.append(BackfillItemResult(content_id=content.content_id, action="skipped", reason="seed_document"))
            continue

        if not _is_ocr_supported_mime(content.mime_type):
            report.skipped += 1
            report.items.append(
                BackfillItemResult(content_id=content.content_id, action="skipped", reason="unsupported_mime_type")
            )
            continue

        if content.processing_version <= 0:
            report.skipped += 1
            report.items.append(
                BackfillItemResult(content_id=content.content_id, action="skipped", reason="invalid_processing_version")
            )
            continue

        if await _has_v11_manifest(storage, content.content_id, content.processing_version):
            report.skipped += 1
            report.items.append(
                BackfillItemResult(content_id=content.content_id, action="skipped", reason="already_has_manifest_1_1")
            )
            continue

        targeted_count += 1

        if dry_run:
            logger.info(
                "[DRY-RUN] Sẽ bổ sung content_id=%s version=v%d mime=%s",
                content.content_id,
                content.processing_version,
                content.mime_type,
            )
            report.processed += 1
            report.items.append(BackfillItemResult(content_id=content.content_id, action="would_process"))
            continue

        if ocr_engine is None:
            ocr_engine = get_ocr_engine()

        try:
            data = await storage.get_object(content.raw_storage_uri)
            result = await ocr_engine.extract(data, content.mime_type)
            raw_doc = result.to_raw_document()
            raw_doc["content_id"] = str(content.content_id)
            raw_doc["mime_type"] = content.mime_type
            raw_doc["processing_version"] = content.processing_version

            await write_ocr_pages(storage, content.content_id, content.processing_version, raw_doc)
            content.ocr_summary = build_ocr_summary(raw_doc)

            chunk_chars = await _current_chunks_char_count(session, content.content_id)
            new_chars = _raw_doc_char_count(raw_doc)
            drift_ratio: float | None = None
            if chunk_chars > 0 or new_chars > 0:
                drift_ratio = abs(new_chars - chunk_chars) / max(chunk_chars, 1)
                if drift_ratio > DRIFT_WARN_THRESHOLD:
                    report.drift_warnings += 1
                    logger.warning(
                        "Cảnh báo lệch ký tự content_id=%s: json_chars=%d chunk_chars=%d (lệch %.1f%% > 5%%)",
                        content.content_id,
                        new_chars,
                        chunk_chars,
                        drift_ratio * 100,
                    )

            await session.commit()
            report.processed += 1
            report.items.append(
                BackfillItemResult(content_id=content.content_id, action="processed", drift_ratio=drift_ratio)
            )
            logger.info(
                "Đã bổ sung content_id=%s version=v%d pages=%d",
                content.content_id,
                content.processing_version,
                result.page_count,
            )
        except Exception as exc:
            await session.rollback()
            report.failed += 1
            report.items.append(
                BackfillItemResult(content_id=content.content_id, action="failed", reason=str(exc))
            )
            logger.exception("Lỗi khi bổ sung content_id=%s: %s", content.content_id, exc)

    return report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bổ sung dữ liệu OCR theo trang (schema 1.1) cho tài liệu cũ.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--content-id", type=uuid.UUID, help="UUID của một DocumentContent cần bổ sung.")
    group.add_argument("--all", action="store_true", help="Quét tất cả tài liệu INDEXED đủ điều kiện.")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ liệt kê tài liệu sẽ xử lý, không ghi DB/MinIO.")
    parser.add_argument("--limit", type=int, default=None, help="Giới hạn số tài liệu được xử lý.")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit phải là số nguyên dương.")
    return args


async def _run_cli(args: argparse.Namespace) -> int:
    storage = get_storage()
    session_factory = get_session_factory()
    async with session_factory() as session:
        report = await backfill_ocr_pages(
            session,
            storage=storage,
            content_id=args.content_id,
            dry_run=args.dry_run,
            limit=args.limit,
        )

    mode = "DRY-RUN" if args.dry_run else "THỰC THI"
    print(
        f"[{mode}] Tổng kết: xử_lý={report.processed}, bỏ_qua={report.skipped}, "
        f"lỗi={report.failed}, cảnh_báo_lệch={report.drift_warnings}"
    )
    return 1 if report.failed > 0 else 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = _parse_args(argv)
    return asyncio.run(_run_cli(args))


if __name__ == "__main__":
    raise SystemExit(main())
