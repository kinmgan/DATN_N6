"""SEC-07: role ứng dụng không xoá/sửa được nhật ký kiểm toán."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.db_roles import provision

pytestmark = pytest.mark.integration

ROLE, PASSWORD = "credit_app_probe", "pr0be'pa%ss"  # ký tự khó: kiểm tra việc quote mật khẩu


@pytest.fixture
async def app_engine(migrated_db):
    await provision(migrated_db, ROLE, PASSWORD)
    await provision(migrated_db, ROLE, PASSWORD)  # chạy lại không lỗi
    engine = create_async_engine(make_url(migrated_db).set(username=ROLE, password=PASSWORD))
    yield engine
    await engine.dispose()


async def _error(engine, sql: str) -> str:
    with pytest.raises(DBAPIError) as exc:
        async with engine.begin() as conn:
            await conn.execute(text(sql))
    return str(exc.value.orig).lower()


@pytest.mark.parametrize(
    "sql",
    [
        "TRUNCATE external_query_records CASCADE",
        "DELETE FROM external_query_records",
        "UPDATE external_query_records SET lookup_key = 'x'",
        "ALTER TABLE external_query_records DISABLE TRIGGER ALL",
        "DROP TRIGGER trg_eqr_append_only ON external_query_records",
        "TRUNCATE users CASCADE",
        "CREATE TABLE hack (id int)",
        "UPDATE alembic_version SET version_num = 'x'",
    ],
)
async def test_app_role_is_denied(app_engine, sql):
    message = await _error(app_engine, sql)
    assert "permission denied" in message or "must be owner" in message


async def test_app_role_can_still_read_and_write(app_engine):
    async with app_engine.begin() as conn:
        await conn.execute(text("SELECT count(*) FROM external_query_records"))
        await conn.execute(text("INSERT INTO companies (company_name, tax_code) VALUES ('Cty role', 'ROLE-1')"))
        await conn.execute(text("UPDATE companies SET company_name = 'Cty 2' WHERE tax_code = 'ROLE-1'"))
        await conn.execute(text("DELETE FROM companies WHERE tax_code = 'ROLE-1'"))


async def test_owner_cannot_truncate_audit_table_by_accident(migrated_db):
    engine = create_async_engine(migrated_db)
    try:
        assert "append-only" in await _error(engine, "TRUNCATE external_query_records CASCADE")
    finally:
        await engine.dispose()
