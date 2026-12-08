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
# AI-03: tắt checkpoint để test không đụng Redis thật; test checkpoint tự bật cấu hình riêng.
os.environ["AGENT_CHECKPOINT_TTL_SECONDS"] = "0"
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
    if os.environ.get("TEST_AS_APP_ROLE"):
        _switch_app_to_restricted_role()
    return TEST_DB


def _switch_app_to_restricted_role() -> None:
    """SEC-07: TEST_AS_APP_ROLE=1 -> code ứng dụng chạy bằng role tối thiểu quyền (fixture vẫn dùng owner)."""
    import asyncio

    from sqlalchemy.engine import make_url

    from app.core.config import get_settings
    from app.db_roles import provision
    from app.infrastructure.database import get_engine, get_session_factory

    role, password = "credit_app_test", "app-test-password"
    asyncio.run(provision(TEST_DB, role, password))
    url = make_url(TEST_DB).set(username=role, password=password)
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    for cached in (get_settings, get_engine, get_session_factory):
        cached.cache_clear()


@pytest.fixture
async def session(migrated_db):
    """Session với dữ liệu sạch cho mỗi test."""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.infrastructure.database import get_session_factory

    async with get_session_factory()() as s:
        yield s
        await s.rollback()
    # Dọn bằng owner, tạm tắt trigger chặn TRUNCATE trên bảng nhật ký (chỉ DB test).
    owner = create_async_engine(TEST_DB)
    async with owner.begin() as c:
        names = (
            await c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'"))
        ).scalars().all()
        no_truncate = (
            await c.execute(
                text(
                    "SELECT c.relname, t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
                    "WHERE NOT t.tgisinternal AND t.tgname LIKE '%no_truncate'"
                )
            )
        ).all()
        for table, trigger in no_truncate:
            await c.execute(text(f'ALTER TABLE "{table}" DISABLE TRIGGER "{trigger}"'))
        await c.execute(text("TRUNCATE " + ", ".join(names) + " CASCADE"))
        for table, trigger in no_truncate:
            await c.execute(text(f'ALTER TABLE "{table}" ENABLE TRIGGER "{trigger}"'))
    await owner.dispose()
