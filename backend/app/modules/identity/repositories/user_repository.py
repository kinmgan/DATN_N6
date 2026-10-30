from __future__ import annotations

from sqlalchemy import select

from app.infrastructure.base_repository import BaseRepository
from app.modules.identity.models import User


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_username(self, username: str) -> User | None:
        return await self.session.scalar(select(User).where(User.username == username))

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email))
