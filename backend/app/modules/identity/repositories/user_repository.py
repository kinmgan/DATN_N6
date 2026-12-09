from __future__ import annotations

from sqlalchemy import func, select

from app.infrastructure.base_repository import BaseRepository
from app.modules.identity.models import User


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_username(self, username: str) -> User | None:
        return await self.session.scalar(select(User).where(User.username == username))

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email))

    async def get_by_email_ci(self, email: str) -> User | None:
        """Khớp email không phân biệt hoa thường (dùng cho lần SSO đầu tiên)."""
        return await self.session.scalar(select(User).where(func.lower(User.email) == email.lower()))

    async def get_by_external_identity(self, tenant_id: str, object_id: str) -> User | None:
        return await self.session.scalar(
            select(User).where(User.external_tenant_id == tenant_id, User.external_object_id == object_id)
        )
