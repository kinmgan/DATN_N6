"""SSO Microsoft: liên kết tài khoản nội bộ với danh tính Entra ID (`tid` + `oid`).

- `auth_provider`: LOCAL (mật khẩu) hoặc MICROSOFT (đã liên kết SSO).
- `external_tenant_id` / `external_object_id`: cặp định danh bất biến phía Microsoft. Luôn cùng NULL
  hoặc cùng có giá trị, và duy nhất theo cặp. Email KHÔNG dùng làm định danh lâu dài (có thể đổi).
- `password_hash` giữ NOT NULL: admin vẫn tạo user bằng mật khẩu, SSO chỉ là thêm một đường đăng nhập.

Revision ID: 0011
Revises: 0010
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN auth_provider VARCHAR(20) NOT NULL DEFAULT 'LOCAL'")
    op.execute("ALTER TABLE users ADD COLUMN external_tenant_id VARCHAR(64)")
    op.execute("ALTER TABLE users ADD COLUMN external_object_id VARCHAR(64)")
    op.execute(
        "ALTER TABLE users ADD CONSTRAINT ck_users_auth_provider "
        "CHECK (auth_provider IN ('LOCAL', 'MICROSOFT'))"
    )
    op.execute(
        "ALTER TABLE users ADD CONSTRAINT ck_users_external_identity "
        "CHECK ((external_tenant_id IS NULL) = (external_object_id IS NULL))"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_users_external_identity ON users (external_tenant_id, external_object_id) "
        "WHERE external_object_id IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_users_external_identity")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_external_identity")
    op.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_auth_provider")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS external_object_id")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS external_tenant_id")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS auth_provider")
