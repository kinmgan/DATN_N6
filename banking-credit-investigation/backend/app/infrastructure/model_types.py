"""Helper dùng chung cho khai báo model (UUID PK, ENUM Postgres đã tạo sẵn bởi migration)."""
import enum
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import mapped_column


def uuid_pk() -> Any:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


def pg_enum(enum_cls: type[enum.Enum], name: str) -> ENUM:
    """ENUM đã được tạo trong migration => create_type=False."""
    return ENUM(enum_cls, name=name, create_type=False)
