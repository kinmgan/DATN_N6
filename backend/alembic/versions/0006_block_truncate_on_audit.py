"""SEC-07: chặn TRUNCATE trên bảng nhật ký kiểm toán `external_query_records`.

Trigger ở 0002 là row-level nên TRUNCATE đi qua được. Trigger statement-level này chặn cả owner
(xoá nhầm). Superuser/owner cố tình vẫn tắt được trigger: lớp chính là role ứng dụng không phải owner,
không có quyền TRUNCATE (`python -m app.db_roles`).

Revision ID: 0006
Revises: 0005
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TRIGGER trg_eqr_no_truncate
        BEFORE TRUNCATE ON external_query_records
        FOR EACH STATEMENT EXECUTE FUNCTION forbid_modification()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_eqr_no_truncate ON external_query_records")
