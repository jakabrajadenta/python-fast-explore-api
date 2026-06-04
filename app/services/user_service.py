import logging
import math
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserListResponse, UserResponse, UserUpdate

logger = logging.getLogger("app.services.user")


class UserService:
    """Business-logic layer: orchestrates repository calls and enforces rules."""

    def __init__(self, db: AsyncSession) -> None:
        self.repo = UserRepository(db)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def list_users(
        self,
        page: int,
        page_size: int,
        is_active: Optional[bool],
    ) -> UserListResponse:
        logger.info("list_users page=%d size=%d is_active=%s", page, page_size, is_active)
        users, total = await self.repo.get_all(page, page_size, is_active)
        total_pages = math.ceil(total / page_size) if page_size else 1
        return UserListResponse(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            data=[UserResponse.model_validate(u) for u in users],
        )

    async def get_user(self, user_id: int) -> UserResponse:
        logger.info("get_user id=%d", user_id)
        user = await self.repo.get_by_id(user_id)
        if not user:
            logger.warning("get_user: not found id=%d", user_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with id={user_id} not found",
            )
        return UserResponse.model_validate(user)

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create_user(self, data: UserCreate) -> UserResponse:
        logger.info("create_user username=%r email=%r", data.username, data.email)
        await self._assert_username_free(data.username)
        await self._assert_email_free(data.email)
        user = await self.repo.create(data)
        logger.info("create_user: created id=%d", user.id)
        return UserResponse.model_validate(user)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    async def update_user(self, user_id: int, data: UserUpdate) -> UserResponse:
        logger.info("update_user id=%d", user_id)
        user = await self._get_or_404(user_id)

        if data.username and data.username != user.username:
            await self._assert_username_free(data.username)
        if data.email and data.email != user.email:
            await self._assert_email_free(data.email)

        updated = await self.repo.update(user, data)
        return UserResponse.model_validate(updated)

    async def activate_user(self, user_id: int) -> UserResponse:
        logger.info("activate_user id=%d", user_id)
        user = await self._get_or_404(user_id)
        if user.is_active:
            logger.info("activate_user: already active id=%d", user_id)
        updated = await self.repo.update(user, UserUpdate(is_active=True))
        return UserResponse.model_validate(updated)

    async def deactivate_user(self, user_id: int) -> UserResponse:
        logger.info("deactivate_user id=%d", user_id)
        user = await self._get_or_404(user_id)
        if not user.is_active:
            logger.info("deactivate_user: already inactive id=%d", user_id)
        updated = await self.repo.update(user, UserUpdate(is_active=False))
        return UserResponse.model_validate(updated)

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    async def delete_user(self, user_id: int) -> None:
        logger.info("delete_user id=%d", user_id)
        user = await self._get_or_404(user_id)
        await self.repo.delete(user)
        logger.info("delete_user: deleted id=%d", user_id)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    async def _get_or_404(self, user_id: int):
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with id={user_id} not found",
            )
        return user

    async def _assert_username_free(self, username: str) -> None:
        if await self.repo.get_by_username(username):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Username '{username}' is already taken",
            )

    async def _assert_email_free(self, email: str) -> None:
        if await self.repo.get_by_email(email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{email}' is already registered",
            )
