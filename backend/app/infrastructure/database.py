"""Async engine + session PostgreSQL, Base declarative dùng chung cho mọi model.

Quy ước giao dịch (unit of work theo request):
- `get_session()` (FastAPI dependency): mở session, commit nếu handler thành công, rollback nếu lỗi.
- Service KHÔNG tự commit; chỉ `flush()` khi cần id/ràng buộc. Việc commit nằm ở dependency/worker.
- Luồng dài (SSE/agent): dùng `session_scope()` để mở các transaction NGẮN, đừng giữ session suốt cả stream.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from enum import Enum
from functools import lru_cache

import anyio
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import ENUM as PgEnum
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base cho mọi model. Metadata này được Alembic dùng để so sánh."""


def pg_enum(enum_cls: type[Enum], name: str) -> PgEnum:
    """Kiểu ENUM đã tồn tại sẵn trong Postgres (tạo bởi migration, không tạo lại)."""
    return PgEnum(
        enum_cls, name=name, create_type=False, values_callable=lambda e: [m.value for m in e]
    )


@lru_cache
def get_engine() -> AsyncEngine:
    s = get_settings()
    return create_async_engine(
        s.database_url,
        echo=s.db_echo,
        pool_size=s.db_pool_size,
        max_overflow=s.db_max_overflow,
        pool_pre_ping=True,
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False, autoflush=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: 1 session / request, commit khi thành công.

    Bọc `rollback()` và `close()` trong `anyio.CancelScope(shield=True)` để khi
    client ngắt kết nối giữa chừng (SSE abort / tab close), kết nối `asyncpg`
    vẫn được hoàn trả sạch sẽ về pool mà không văng `CancelledError` trong `do_terminate`.
    """
    session = get_session_factory()()
    try:
        yield session
        await session.commit()
    except BaseException:
        with anyio.CancelScope(shield=True):
            await session.rollback()
        raise
    finally:
        with anyio.CancelScope(shield=True):
            await session.close()


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Dùng ngoài request (worker, script, stream dài): transaction ngắn, tự commit."""
    session = get_session_factory()()
    try:
        yield session
        await session.commit()
    except BaseException:
        with anyio.CancelScope(shield=True):
            await session.rollback()
        raise
    finally:
        with anyio.CancelScope(shield=True):
            await session.close()


async def ping_database() -> bool:
    async with get_engine().connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True


async def dispose_engine() -> None:
    if get_engine.cache_info().currsize:
        await get_engine().dispose()
        get_engine.cache_clear()
        get_session_factory.cache_clear()
