"""SEC-07: tạo/cập nhật role Postgres tối thiểu quyền cho ứng dụng.  `python -m app.db_roles`

Chạy bằng `DATABASE_URL` của OWNER, sau `alembic upgrade head` (compose prod: service `migrate`).
Biến môi trường: `APP_DB_USER` (mặc định credit_app), `APP_DB_PASSWORD` (bắt buộc).
Idempotent: chạy lại mỗi lần deploy hoặc sau khi restore để cấp đúng quyền cho bảng mới.

Role ứng dụng: không phải owner (không DROP TRIGGER / ALTER TABLE được), không TRUNCATE, không DDL;
trên bảng nhật ký kiểm toán chỉ SELECT + INSERT.
"""

from __future__ import annotations

import asyncio
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import get_settings

APPEND_ONLY_TABLES = ("external_query_records",)


async def _run(conn: AsyncConnection, template: str, *args: str) -> None:
    """DDL không nhận bind param: để Postgres tự quote bằng format(%I / %L) rồi mới chạy."""
    params = {f"a{i}": a for i, a in enumerate(args)}
    placeholders = "".join(f", CAST(:a{i} AS text)" for i in range(len(args)))
    sql = await conn.scalar(text(f"SELECT format(CAST(:tpl AS text){placeholders})"), {"tpl": template, **params})
    await conn.exec_driver_sql(sql)


async def provision(database_url: str, role: str, password: str) -> None:
    if not password:
        raise SystemExit("Thiếu APP_DB_PASSWORD")
    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as conn:
            owner = await conn.scalar(text("SELECT current_user"))
            if role == owner:
                raise SystemExit(f"APP_DB_USER trùng với owner '{owner}': phải là role khác")
            database = await conn.scalar(text("SELECT current_database()"))

            exists = await conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": role})
            if not exists:
                await _run(conn, "CREATE ROLE %I", role)
            await _run(
                conn,
                "ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L",
                role,
                password,
            )
            await _run(conn, "GRANT CONNECT ON DATABASE %I TO %I", database, role)
            await _run(conn, "GRANT USAGE ON SCHEMA public TO %I", role)
            await _run(conn, "REVOKE CREATE ON SCHEMA public FROM %I", role)
            await _run(conn, "REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I", role)
            await _run(conn, "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO %I", role)
            for table in APPEND_ONLY_TABLES:
                await _run(conn, "REVOKE UPDATE, DELETE ON %I FROM %I", table, role)
            await _run(conn, "REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM %I", role)
            await _run(conn, "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO %I", role)
            await _run(
                conn,
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO %I",
                role,
            )
            await _run(conn, "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO %I", role)
    finally:
        await engine.dispose()


def main() -> None:
    role = os.environ.get("APP_DB_USER") or "credit_app"
    asyncio.run(provision(get_settings().database_url, role, os.environ.get("APP_DB_PASSWORD", "")))
    print(f"db_roles: đã cấp quyền tối thiểu cho role '{role}'")


if __name__ == "__main__":
    main()
