import logging
import math
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate

logger = logging.getLogger("app.repositories.user")


class UserRepository:
    """Data-access layer: raw database queries, no business logic."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    async def count(self, is_active: Optional[bool] = None) -> int:
        query = select(func.count(User.id))
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        result = await self.db.execute(query)
        return result.scalar_one()

    async def get_all(
        self,
        page: int,
        page_size: int,
        is_active: Optional[bool] = None,
    ) -> tuple[list[User], int]:
        total = await self.count(is_active)

        query = select(User).order_by(User.id)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(query)
        users = list(result.scalars().all())
        logger.debug("Fetched %d/%d users (page=%d, size=%d)", len(users), total, page, page_size)
        return users, total

    async def get_by_id(self, user_id: int) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    async def create(self, data: UserCreate) -> User:
        user = User(**data.model_dump())
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        logger.info("Created user id=%d username=%r", user.id, user.username)
        return user

    async def update(self, user: User, data: UserUpdate) -> User:
        payload = data.model_dump(exclude_none=True)
        for field, value in payload.items():
            setattr(user, field, value)
        await self.db.commit()
        await self.db.refresh(user)
        logger.info("Updated user id=%d fields=%s", user.id, list(payload.keys()))
        return user

    async def delete(self, user: User) -> None:
        await self.db.delete(user)
        await self.db.commit()
        logger.info("Deleted user id=%d username=%r", user.id, user.username)
