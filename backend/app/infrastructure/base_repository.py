"""Generic CRUD repository. Mỗi module kế thừa và thêm truy vấn riêng.

    class UserRepository(BaseRepository[User]):
        model = User
        async def get_by_username(self, username): ...
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.infrastructure.database import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, session: AsyncSession):
        self.session = session

    # ---- đọc ------------------------------------------------------------
    async def get(self, id_: Any) -> ModelT | None:
        return await self.session.get(self.model, id_)

    async def get_or_raise(self, id_: Any) -> ModelT:
        obj = await self.get(id_)
        if obj is None:
            raise NotFoundError(f"{self.model.__name__} không tồn tại", details={"id": str(id_)})
        return obj

    async def list(
        self,
        *,
        where: Sequence[ColumnElement[bool]] = (),
        order_by: Sequence[Any] = (),
        offset: int = 0,
        limit: int = 50,
    ) -> list[ModelT]:
        stmt = select(self.model).where(*where).order_by(*order_by).offset(offset).limit(limit)
        return list((await self.session.scalars(stmt)).all())

    async def count(self, *, where: Sequence[ColumnElement[bool]] = ()) -> int:
        stmt = select(func.count()).select_from(self.model).where(*where)
        return int(await self.session.scalar(stmt) or 0)

    async def exists(self, *, where: Sequence[ColumnElement[bool]]) -> bool:
        stmt = select(select(self.model).where(*where).exists())
        return bool(await self.session.scalar(stmt))

    async def first(self, *, where: Sequence[ColumnElement[bool]]) -> ModelT | None:
        return await self.session.scalar(select(self.model).where(*where).limit(1))

    # ---- ghi ------------------------------------------------------------
    async def add(self, obj: ModelT, *, flush: bool = True) -> ModelT:
        self.session.add(obj)
        if flush:
            await self.session.flush()
        return obj

    async def create(self, **values: Any) -> ModelT:
        return await self.add(self.model(**values))

    async def add_many(self, objs: Sequence[ModelT], *, flush: bool = True) -> Sequence[ModelT]:
        self.session.add_all(objs)
        if flush:
            await self.session.flush()
        return objs

    async def update(self, obj: ModelT, **values: Any) -> ModelT:
        for k, v in values.items():
            setattr(obj, k, v)
        await self.session.flush()
        return obj

    async def delete(self, obj: ModelT) -> None:
        await self.session.delete(obj)
        await self.session.flush()
