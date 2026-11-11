"""Enum dùng chung - ánh xạ 1-1 với các TYPE ... AS ENUM trong schema.sql.

Giá trị Python == giá trị trong Postgres. Nếu sửa enum ở DB, sửa cả ở đây (và viết migration).
"""

from __future__ import annotations

import enum


class _StrEnum(str, enum.Enum):
    def __str__(self) -> str:  # str(Enum.X) -> "X"
        return self.value


class UserRole(_StrEnum):
    ADMIN = "ADMIN"
    ANALYST = "ANALYST"


class ApplicationStatus(_StrEnum):
    ONBOARDED = "ONBOARDED"
    IN_PROCESSING = "IN_PROCESSING"
    CLOSED = "CLOSED"


class WorkspaceStatus(_StrEnum):
    CREATED = "CREATED"
    READY = "READY"
    CLOSED = "CLOSED"


class AssignmentStatus(_StrEnum):
    ASSIGNED = "ASSIGNED"
    REVOKED = "REVOKED"
    SUSPENDED = "SUSPENDED"


class SourceSystemStatus(_StrEnum):
    HEALTHY = "HEALTHY"
    UNAVAILABLE = "UNAVAILABLE"
    MAINTENANCE = "MAINTENANCE"


class DocumentProcessingStatus(_StrEnum):
    PENDING = "PENDING"
    TEXT_EXTRACTED = "TEXT_EXTRACTED"
    INDEXED = "INDEXED"
    FAILED = "FAILED"


class TurnStatus(_StrEnum):
    RECEIVED = "RECEIVED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    CANCELED = "CANCELED"
    FAILED = "FAILED"


class RunStatus(_StrEnum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELED = "CANCELED"


class TerminationReason(_StrEnum):
    GOAL_REACHED = "GOAL_REACHED"
    ANSWERED_FROM_CONTEXT = "ANSWERED_FROM_CONTEXT"
    MAX_STEPS_EXCEEDED = "MAX_STEPS_EXCEEDED"
    USER_ABORTED = "USER_ABORTED"
    TIMEOUT = "TIMEOUT"
    EXTERNAL_SOURCE_ERROR = "EXTERNAL_SOURCE_ERROR"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    SYSTEM_CRASH = "SYSTEM_CRASH"


class RatingEnum(_StrEnum):
    GOOD = "GOOD"
    BAD = "BAD"


class FeedbackReason(_StrEnum):
    WRONG_CITATION = "WRONG_CITATION"
    HALLUCINATED_EVIDENCE = "HALLUCINATED_EVIDENCE"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    OUTDATED_SOURCE = "OUTDATED_SOURCE"
    CALCULATION_ERROR = "CALCULATION_ERROR"
    WRONG_SCOPE_AGGREGATION = "WRONG_SCOPE_AGGREGATION"
    UNJUSTIFIED_REASONING = "UNJUSTIFIED_REASONING"
    POLICY_VIOLATION = "POLICY_VIOLATION"
    CONTRADICTORY_CONCLUSION = "CONTRADICTORY_CONCLUSION"
    OTHER = "OTHER"
