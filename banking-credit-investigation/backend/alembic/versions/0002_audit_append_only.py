"""Chặn UPDATE/DELETE trên bảng audit external_query_records (append-only, UC-04).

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
        CREATE OR REPLACE FUNCTION forbid_audit_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Bảng % là append-only: không cho phép % ', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_external_query_records_immutable
        BEFORE UPDATE OR DELETE ON external_query_records
        FOR EACH ROW EXECUTE FUNCTION forbid_audit_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_external_query_records_immutable ON external_query_records")
    op.execute("DROP FUNCTION IF EXISTS forbid_audit_mutation()")
