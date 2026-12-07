"""Cấu hình test.

- Unit test: không cần hạ tầng.
- Integration/e2e: cần Postgres có pgvector. Đặt TEST_DATABASE_URL (DB RIÊNG, sẽ bị xoá sạch schema!), ví dụ:
    TEST_DATABASE_URL=postgresql+asyncpg://credit:credit@localhost:5432/credit_test make test
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
if TEST_DB:
    os.environ["DATABASE_URL"] = TEST_DB  # phải đặt TRƯỚC khi import app
os.environ.setdefault("ENV", "test")
# SEC-02: tắt khoá đăng nhập mặc định để bộ đếm trong Redis thật (nếu máy dev đang chạy) không làm test chập chờn.
os.environ["LOGIN_THROTTLE_ENABLED"] = "false"
# AI-04: tắt hạn mức mặc định cho test dùng session giả; test hạn mức tự bật cấu hình riêng.
os.environ["EXTERNAL_DAILY_QUOTA_CIC"] = "0"
os.environ["EXTERNAL_DAILY_QUOTA_T24"] = "0"
os.environ["EXTERNAL_MODE"] = "mock"
# Ép từng hệ thống về mock: biến EXTERNAL_MODE_<SYS> trong .env của máy dev (vd DMS=real/R2) sẽ ghi đè mode chung.
for _sys in ("DMS", "CIC", "T24", "LOS"):
    os.environ[f"EXTERNAL_MODE_{_sys}"] = "mock"
os.environ.setdefault("SEED_DIR", str(Path(__file__).resolve().parents[2] / "seed"))
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-0123")

BACKEND = Path(__file__).resolve().parents[1]


def pytest_collection_modifyitems(config, items):
    if TEST_DB:
        return
    skip = pytest.mark.skip(reason="cần TEST_DATABASE_URL (Postgres + pgvector)")
    for item in items:
        if "integration" in item.keywords or "e2e" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def migrated_db():
    """Tạo lại schema sạch rồi `alembic upgrade head` (subprocess: alembic env tự chạy event loop)."""
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def reset():
        eng = create_async_engine(TEST_DB)
        async with eng.begin() as c:
            await c.execute(text("DROP SCHEMA public CASCADE"))
            await c.execute(text("CREATE SCHEMA public"))
        await eng.dispose()

    asyncio.run(reset())
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)
    return TEST_DB


@pytest.fixture
async def session(migrated_db):
    """Session với dữ liệu sạch cho mỗi test (TRUNCATE không bị trigger append-only chặn)."""
    from sqlalchemy import text

    from app.infrastructure.database import get_engine, get_session_factory

    async with get_session_factory()() as s:
        yield s
        await s.rollback()
    async with get_engine().begin() as c:
        names = (
            await c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'"))
        ).scalars().all()
        await c.execute(text("TRUNCATE " + ", ".join(names) + " CASCADE"))
