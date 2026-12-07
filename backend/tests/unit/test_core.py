import re
import uuid
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core import enums
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.identity.dtos.auth import ChangePasswordRequest, LoginRequest
from app.modules.identity.models import User
from app.modules.identity.services.auth_service import AuthService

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


def test_auth_dtos_validation():
    req = LoginRequest(username="  analyst01  ", password="secret")
    assert req.username == "analyst01"

    with pytest.raises(ValidationError):
        LoginRequest(username="   ", password="secret")
    with pytest.raises(ValidationError):
        LoginRequest(username="a" * 101, password="secret")
    with pytest.raises(ValidationError):
        LoginRequest(username="analyst01", password="")

    cp = ChangePasswordRequest(current_password="old", new_password="newpassword")
    assert cp.new_password == "newpassword"
    with pytest.raises(ValidationError):
        ChangePasswordRequest(current_password="old", new_password="12345")


async def test_auth_service_unit():
    class _FakeUserRepo:
        def __init__(self, users: list[User]):
            self.by_id = {u.user_id: u for u in users}
            self.by_username = {u.username: u for u in users}

        async def get_by_username(self, username: str) -> User | None:
            return self.by_username.get(username)

        async def get(self, id_: uuid.UUID) -> User | None:
            return self.by_id.get(id_)

        async def update(self, obj: User, **values) -> User:
            for k, v in values.items():
                setattr(obj, k, v)
            return obj

    admin = User(
        user_id=uuid.uuid4(),
        username="admin",
        email="admin@example.com",
        password_hash=hash_password("admin123"),
        role=enums.UserRole.ADMIN,
        is_active=True,
    )
    analyst = User(
        user_id=uuid.uuid4(),
        username="analyst",
        email="analyst@example.com",
        password_hash=hash_password("analyst123"),
        role=enums.UserRole.ANALYST,
        is_active=True,
    )

    svc = AuthService(session=None)  # type: ignore[arg-type]
    svc.users = _FakeUserRepo([admin, analyst])  # type: ignore[assignment]

    # 1. Đăng nhập thành công ADMIN & ANALYST
    tok_adm, u_adm = await svc.login("admin", "admin123")
    assert u_adm.role == enums.UserRole.ADMIN
    assert decode_access_token(tok_adm)["role"] == "ADMIN"

    tok_ana, u_ana = await svc.login("analyst", "analyst123")
    assert u_ana.role == enums.UserRole.ANALYST
    assert (await svc.authenticate_token(tok_ana)).user_id == analyst.user_id

    # 2. Sai username hoặc sai password -> UnauthorizedError
    with pytest.raises(UnauthorizedError):
        await svc.login("unknown", "analyst123")
    with pytest.raises(UnauthorizedError):
        await svc.login("analyst", "wrongpass")

    # 3. Đổi mật khẩu
    with pytest.raises(UnauthorizedError):
        await svc.change_password(analyst, "wrongpass", "newpass123")
    await svc.change_password(analyst, "analyst123", "newpass123")
    assert verify_password("newpass123", analyst.password_hash)

    # 4. Khoá tài khoản (is_active = False) -> chặn cả login lẫn authenticate_token
    analyst.is_active = False
    with pytest.raises(UnauthorizedError):
        await svc.login("analyst", "newpass123")
    with pytest.raises(UnauthorizedError):
        await svc.authenticate_token(tok_ana)


class _FakeRedis:
    """Redis giả tối thiểu (set/mget) cho test thu hồi token."""

    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = value

    async def mget(self, keys: list[str]) -> list[str | None]:
        return [self.data.get(k) for k in keys]


def _auth_service_with(users: list[User]) -> AuthService:
    class _Repo:
        async def get_by_username(self, username: str) -> User | None:
            return next((u for u in users if u.username == username), None)

        async def get(self, id_: uuid.UUID) -> User | None:
            return next((u for u in users if u.user_id == id_), None)

        async def update(self, obj: User, **values) -> User:
            for k, v in values.items():
                setattr(obj, k, v)
            return obj

    svc = AuthService(session=None)  # type: ignore[arg-type]
    svc.users = _Repo()  # type: ignore[assignment]
    return svc


def _make_user(pw: str = "analyst123") -> User:
    return User(
        user_id=uuid.uuid4(),
        username="analyst",
        email="a@example.com",
        password_hash=hash_password(pw),
        role=enums.UserRole.ANALYST,
        is_active=True,
    )


async def test_logout_revokes_token(monkeypatch):
    from app.modules.identity.services import token_revocation

    fake = _FakeRedis()
    monkeypatch.setattr(token_revocation, "get_redis", lambda: fake)
    user = _make_user()
    svc = _auth_service_with([user])

    token, _ = await svc.login("analyst", "analyst123")
    assert "jti" in decode_access_token(token)
    assert (await svc.authenticate_token(token)).user_id == user.user_id

    await svc.logout(token)
    with pytest.raises(UnauthorizedError):
        await svc.authenticate_token(token)

    # token mới (jti khác) vẫn dùng được
    token2, _ = await svc.login("analyst", "analyst123")
    assert (await svc.authenticate_token(token2)).user_id == user.user_id


async def test_change_password_invalidates_old_tokens(monkeypatch):
    import time

    from app.modules.identity.services import token_revocation

    fake = _FakeRedis()
    monkeypatch.setattr(token_revocation, "get_redis", lambda: fake)
    user = _make_user()
    svc = _auth_service_with([user])

    token, _ = await svc.login("analyst", "analyst123")
    await svc.change_password(user, "analyst123", "newpass123")
    with pytest.raises(UnauthorizedError):
        await svc.authenticate_token(token)

    # token phát sau mốc valid_after (>= 1s sau) hợp lệ
    fake.data[f"auth:valid_after:{user.user_id}"] = str(int(time.time()) - 5)
    token2, _ = await svc.login("analyst", "newpass123")
    assert (await svc.authenticate_token(token2)).user_id == user.user_id


async def test_revocation_fail_open_when_redis_down(monkeypatch):
    from app.modules.identity.services import token_revocation

    class _Broken:
        async def mget(self, keys):
            raise ConnectionError("redis down")

        async def set(self, *a, **k):
            raise ConnectionError("redis down")

    monkeypatch.setattr(token_revocation, "get_redis", lambda: _Broken())
    user = _make_user()
    svc = _auth_service_with([user])
    token, _ = await svc.login("analyst", "analyst123")
    # Redis chết: vẫn xác thực được (fail-open), kiểm tra DB is_active vẫn hiệu lực
    assert (await svc.authenticate_token(token)).user_id == user.user_id
    await svc.logout(token)  # không ném lỗi
    user.is_active = False
    with pytest.raises(UnauthorizedError):
        await svc.authenticate_token(token)
