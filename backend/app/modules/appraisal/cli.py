"""CLI của module appraisal.

Cách chạy (từ thư mục `backend/`):
    python -m app.modules.appraisal.cli seed
    python -m app.modules.appraisal.cli backfill   # tạo trang và xếp hàng sinh cho hồ sơ đã READY
    python -m app.modules.appraisal.cli apply-screening   # thêm cổng sàng lọc vào template đang kích hoạt
    python -m app.modules.appraisal.cli apply-cross-checks  # thêm vay dài hạn và mục Đối chiếu chéo
    python -m app.modules.appraisal.cli apply-judgement     # nâng cấp Điểm cần làm rõ & Đánh giá tổng hợp
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import select

import app.modules.registry  # noqa: F401  # đăng ký đủ bảng vào Base.metadata (FK tới users, workspaces...)
from app.core.enums import WorkspaceStatus
from app.infrastructure.database import dispose_engine, session_scope
from app.modules.appraisal.services.page_bootstrap import enqueue_appraisal_on_ready
from app.modules.appraisal.services.template_service import AppraisalTemplateService
from app.modules.workspace.models import Workspace


async def _cmd_seed() -> None:
    try:
        async with session_scope() as session:
            tpl, created = await AppraisalTemplateService(session).seed_default_template()
            if created:
                print(f"Đã tạo và kích hoạt template mặc định: {tpl.name} ({tpl.template_id})")
            else:
                print(f"Đã có template kích hoạt, bỏ qua seed: {tpl.name} ({tpl.template_id})")
    finally:
        await dispose_engine()


async def _cmd_backfill() -> None:
    try:
        async with session_scope() as session:
            ready = list(
                (
                    await session.scalars(
                        select(Workspace.workspace_id).where(Workspace.status == WorkspaceStatus.READY)
                    )
                ).all()
            )
        enqueued = 0
        for workspace_id in ready:
            enqueued += await enqueue_appraisal_on_ready(workspace_id)
        print(f"Hồ sơ READY: {len(ready)}; đã xếp hàng sinh: {enqueued} (còn lại đã sinh hoặc thiếu điều kiện).")
    finally:
        await dispose_engine()


async def _cmd_apply_screening() -> None:
    try:
        async with session_scope() as session:
            changes = await AppraisalTemplateService(session).apply_screening_defaults()
        if not changes:
            print("Template đang kích hoạt đã có cổng sàng lọc, không có gì để làm.")
        for change in changes:
            print(f"- {change}")
    finally:
        await dispose_engine()


async def _cmd_apply_cross_checks() -> None:
    try:
        async with session_scope() as session:
            changes = await AppraisalTemplateService(session).apply_cross_check_defaults()
        if not changes:
            print("Template đang kích hoạt đã có mục Đối chiếu chéo và vay dài hạn, không có gì để làm.")
        for change in changes:
            print(f"- {change}")
    finally:
        await dispose_engine()


async def _cmd_apply_judgement() -> None:
    try:
        async with session_scope() as session:
            changes = await AppraisalTemplateService(session).apply_judgement_defaults()
        if not changes:
            print("Template đang kích hoạt đã có mục Điểm cần làm rõ và Đánh giá tổng hợp, không có gì để làm.")
        for change in changes:
            print(f"- {change}")
    finally:
        await dispose_engine()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.modules.appraisal.cli", description="Appraisal module CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="Tạo và kích hoạt template thẩm định mặc định (Phụ lục A) nếu chưa có")
    sub.add_parser("backfill", help="Tạo trang và xếp hàng sinh cho hồ sơ đã READY chưa có lần sinh nào")
    sub.add_parser("apply-screening", help="Thêm field và section sàng lọc vào template đang kích hoạt")
    sub.add_parser("apply-cross-checks", help="Thêm field vay dài hạn và section Đối chiếu chéo vào template kích hoạt")
    sub.add_parser("apply-judgement", help="Nâng cấp Điểm cần làm rõ và thêm Đánh giá tổng hợp vào template kích hoạt")
    return parser


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    if args.command == "seed":
        asyncio.run(_cmd_seed())
    elif args.command == "backfill":
        asyncio.run(_cmd_backfill())
    elif args.command == "apply-screening":
        asyncio.run(_cmd_apply_screening())
    elif args.command == "apply-cross-checks":
        asyncio.run(_cmd_apply_cross_checks())
    elif args.command == "apply-judgement":
        asyncio.run(_cmd_apply_judgement())


if __name__ == "__main__":
    main()
