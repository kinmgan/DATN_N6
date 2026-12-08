"""CLI của module appraisal.

Cách chạy (từ thư mục `backend/`):
    python -m app.modules.appraisal.cli seed
"""

from __future__ import annotations

import argparse
import asyncio
import sys

import app.modules.registry  # noqa: F401  # đăng ký đủ bảng vào Base.metadata (FK tới users, workspaces...)
from app.infrastructure.database import dispose_engine, session_scope
from app.modules.appraisal.services.template_service import AppraisalTemplateService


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.modules.appraisal.cli", description="Appraisal module CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="Tạo và kích hoạt template thẩm định mặc định (Phụ lục A) nếu chưa có")
    return parser


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    if args.command == "seed":
        asyncio.run(_cmd_seed())


if __name__ == "__main__":
    main()
