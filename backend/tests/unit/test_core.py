import re
import uuid
from pathlib import Path

import pytest

from app.core import enums
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SCHEMA = Path(__file__).resolve().parents[2] / "alembic" / "sql" / "0001_schema.sql"


def test_password_roundtrip():
    h = hash_password("s3cret")
    assert verify_password("s3cret", h)
    assert not verify_password("wrong", h)
    assert not verify_password("x", "not-a-hash")


def test_jwt_roundtrip_and_tamper():
    uid = uuid.uuid4()
    token = create_access_token(uid, "ANALYST")
    assert decode_access_token(token)["sub"] == str(uid)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token + "x")


def _sql_enums() -> dict[str, list[str]]:
    sql = SCHEMA.read_text(encoding="utf-8")
    out = {}
    for name, body in re.findall(r"CREATE TYPE (\w+)\s+AS ENUM \((.*?)\);", sql, flags=re.S):
        out[name] = re.findall(r"'([A-Z_]+)'", body)
    return out


PY_ENUMS = {
    "workspace_status": enums.WorkspaceStatus,
    "application_status": enums.ApplicationStatus,
    "rating_enum": enums.RatingEnum,
    "turn_status": enums.TurnStatus,
    "document_processing_status": enums.DocumentProcessingStatus,
    "user_role": enums.UserRole,
    "assignment_status": enums.AssignmentStatus,
    "source_system_status": enums.SourceSystemStatus,
    "run_status": enums.RunStatus,
    "termination_reason": enums.TerminationReason,
    "feedback_reason_enum": enums.FeedbackReason,
}


def test_python_enums_match_schema_sql():
    """Enum Python phải khớp 1-1 với TYPE ... AS ENUM trong schema.sql."""
    sql_enums = _sql_enums()
    assert set(sql_enums) == set(PY_ENUMS)
    for name, cls in PY_ENUMS.items():
        assert sorted(m.value for m in cls) == sorted(sql_enums[name]), name
