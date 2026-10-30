"""Trigger: (1) tự cập nhật conversation_threads.updated_at; (2) chặn UPDATE/DELETE bảng nhật ký kiểm toán.

NFR-004: "Các thao tác phục vụ lưu vết phải được lưu theo cơ chế không cho phép chỉnh sửa sau khi ghi."
`external_query_records` là bảng nhật ký truy cập nguồn ngoài (UC-04) nên append-only.

LƯU Ý: DELETE bị chặn kể cả khi xoá dây chuyền (ON DELETE CASCADE từ workspaces / investigation_runs).
Workspace không bị xoá cứng - chỉ chuyển CLOSED - nên đây là hành vi mong muốn. Nếu cần xoá dữ liệu test,
dùng TRUNCATE (không bị trigger row-level chặn) hoặc tạo lại DB.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_conversation_threads_updated_at
        BEFORE UPDATE ON conversation_threads
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION forbid_modification() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION '% on % is not allowed: append-only audit table', TG_OP, TG_TABLE_NAME
                USING ERRCODE = 'restrict_violation';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_eqr_append_only
        BEFORE UPDATE OR DELETE ON external_query_records
        FOR EACH ROW EXECUTE FUNCTION forbid_modification()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_eqr_append_only ON external_query_records")
    op.execute("DROP FUNCTION IF EXISTS forbid_modification()")
    op.execute("DROP TRIGGER IF EXISTS trg_conversation_threads_updated_at ON conversation_threads")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
