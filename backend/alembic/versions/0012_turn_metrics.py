"""Bảng `turn_metrics`: số đo hiệu năng mỗi lượt hỏi (TTFT, first text, last text, tổng thời gian...).

Phục vụ trang "Hiệu năng AI" của Admin (percentile p50/p95/p99 tính bằng `percentile_cont`).
Chỉ THÊM bảng, không đổi bảng cũ. Backfill `total_ms` cho lượt cũ đã có run kết thúc
(`completed_at - created_at` của lượt); các mốc còn lại để NULL vì trước đây chưa đo. Cột `origin` tách
lượt chat (CHAT) khỏi lượt sinh nền của trang thẩm định (APPRAISAL).

Revision ID: 0012
Revises: 0011
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE turn_metrics (
            turn_id        UUID PRIMARY KEY REFERENCES interaction_turns(turn_id) ON DELETE CASCADE,
            run_id         UUID REFERENCES investigation_runs(run_id) ON DELETE SET NULL,
            origin         VARCHAR(20) NOT NULL DEFAULT 'CHAT',
            model_name     VARCHAR(100),
            ttft_ms        INTEGER,
            first_text_ms  INTEGER,
            last_text_ms   INTEGER,
            total_ms       INTEGER NOT NULL,
            thinking_ms    INTEGER,
            generating_ms  INTEGER,
            tool_ms        INTEGER NOT NULL DEFAULT 0,
            llm_calls      SMALLINT NOT NULL DEFAULT 0,
            tool_calls     SMALLINT NOT NULL DEFAULT 0,
            created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_turn_metrics_ttft_first_text
                CHECK (ttft_ms IS NULL OR first_text_ms IS NULL OR ttft_ms <= first_text_ms),
            CONSTRAINT ck_turn_metrics_first_last_text
                CHECK (first_text_ms IS NULL OR last_text_ms IS NULL OR first_text_ms <= last_text_ms)
        )
        """
    )
    op.execute("CREATE INDEX ix_turn_metrics_created ON turn_metrics (created_at DESC)")
    op.execute("CREATE INDEX ix_turn_metrics_model_created ON turn_metrics (model_name, created_at DESC)")
    op.execute("CREATE INDEX ix_turn_metrics_origin_created ON turn_metrics (origin, created_at DESC)")
    op.execute(
        """
        INSERT INTO turn_metrics (turn_id, run_id, model_name, total_ms, created_at)
        SELECT t.turn_id,
               r.run_id,
               r.model_name,
               GREATEST(0, ROUND(EXTRACT(EPOCH FROM (r.completed_at - t.created_at)) * 1000))::int,
               r.completed_at
        FROM interaction_turns t
        JOIN investigation_runs r ON r.run_id = t.investigation_run_id
        WHERE r.completed_at IS NOT NULL
        """
    )
    # Lượt sinh nền của trang thẩm định
    op.execute(
        """
        UPDATE turn_metrics SET origin = 'APPRAISAL'
        WHERE turn_id IN (SELECT turn_id FROM appraisal_generations WHERE turn_id IS NOT NULL)
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS turn_metrics")
