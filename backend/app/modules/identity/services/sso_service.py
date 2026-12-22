"""Đăng nhập SSO Microsoft: id_token hợp lệ + tài khoản nội bộ đã được admin cấp -> JWT nội bộ.

Quy tắc liên kết (bảo mật):
- KHÔNG tự tạo tài khoản. Người không có trong bảng `users` (hoặc bị khoá) bị từ chối.
- Lần đầu: khớp theo email với user admin đã tạo, rồi lưu cặp `tid` + `oid`. Các lần sau chỉ khớp theo
  `tid` + `oid` (bất biến), đổi email bên Microsoft không ảnh hưởng.
- User đã liên kết với một danh tính khác thì không cho liên kết thêm bằng email.
Vai trò (ADMIN/ANALYST) vẫn lấy từ DB nội bộ.
"""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import UserRole
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import create_access_token
from app.modules.identity.models import User
from app.modules.identity.repositories.user_repository import UserRepository
from app.modules.identity.services.microsoft_token import MicrosoftTokenVerifier, get_default_verifier

logger = logging.getLogger(__name__)

_NOT_PROVISIONED = "Tài khoản Microsoft này chưa được cấp quyền truy cập hệ thống, vui lòng liên hệ quản trị viên"


class SsoService:
    def __init__(self, session: AsyncSession, verifier: MicrosoftTokenVerifier | None = None):
        self.users = UserRepository(session)
        self.verifier = verifier or get_default_verifier()

    async def login_microsoft(
        self, id_token: str, expected_role: UserRole | None = None
    ) -> tuple[str, User]:
        if not get_settings().sso_microsoft_enabled:
            raise NotFoundError("Đăng nhập Microsoft chưa được bật")

        identity = await self.verifier.verify(id_token)

        user = await self.users.get_by_external_identity(identity.tenant_id, identity.object_id)
        if user is None and identity.email:
            candidate = await self.users.get_by_email_ci(identity.email)
            role_ok = expected_role is None or (candidate is not None and candidate.role == expected_role)
            if candidate is not None and candidate.external_object_id is None and role_ok:
                user = await self.users.update(
                    candidate,
                    auth_provider="MICROSOFT",
                    external_tenant_id=identity.tenant_id,
                    external_object_id=identity.object_id,
                )
                logger.info("Đã liên kết SSO Microsoft cho user %s (tid=%s)", user.user_id, identity.tenant_id)

        role_mismatch = expected_role is not None and user is not None and user.role != expected_role
        if user is None or not user.is_active or role_mismatch:
            logger.warning(
                "SSO Microsoft bị từ chối: không hợp lệ hoặc không khớp portal (tid=%s)",
                identity.tenant_id,
            )
            raise ForbiddenError(_NOT_PROVISIONED)

        return create_access_token(user.user_id, user.role.value), user
