"""Thêm index tối ưu cho bảng external_query_records (UC-04 Audit Log).

Index mới (composite với queried_at DESC) giúp tăng tốc:
- Lọc/sắp xếp theo thời gian (ix_eqr_queried_at)
- Lọc theo workspace + thời gian (ix_eqr_ws_queried)
- Lọc theo user + thời gian – partial (ix_eqr_user_queried)
- Lọc theo run_id – partial (ix_eqr_run)

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_eqr_queried_at "
        "ON external_query_records (queried_at DESC);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_eqr_ws_queried "
        "ON external_query_records (workspace_id, queried_at DESC);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_eqr_user_queried "
        "ON external_query_records (user_id, queried_at DESC) WHERE user_id IS NOT NULL;"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_eqr_run "
        "ON external_query_records (run_id) WHERE run_id IS NOT NULL;"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_eqr_run;")
    op.execute("DROP INDEX IF EXISTS ix_eqr_user_queried;")
    op.execute("DROP INDEX IF EXISTS ix_eqr_ws_queried;")
    op.execute("DROP INDEX IF EXISTS ix_eqr_queried_at;")
