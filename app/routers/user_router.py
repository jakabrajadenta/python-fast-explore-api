import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.user import UserCreate, UserListResponse, UserResponse, UserUpdate
from app.services.user_service import UserService

logger = logging.getLogger("app.routers.user")

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


def _svc(db: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(db)


# ---------------------------------------------------------------------------
# GET /api/v1/users
# ---------------------------------------------------------------------------
@router.get(
    "",
    response_model=UserListResponse,
    summary="List users",
    description="Returns a paginated list of users. Filter by `is_active` to narrow results.",
)
async def list_users(
    page: int = Query(1, ge=1, description="Page number (starts at 1)"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    is_active: Optional[bool] = Query(None, description="Filter by active status (omit = all)"),
    svc: UserService = Depends(_svc),
) -> UserListResponse:
    return await svc.list_users(page, page_size, is_active)


# ---------------------------------------------------------------------------
# GET /api/v1/users/{user_id}
# ---------------------------------------------------------------------------
@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID",
)
async def get_user(
    user_id: int,
    svc: UserService = Depends(_svc),
) -> UserResponse:
    return await svc.get_user(user_id)


# ---------------------------------------------------------------------------
# POST /api/v1/users
# ---------------------------------------------------------------------------
@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create user",
    description=(
        "Creates a new user. `username`, `email`, and `full_name` are required. "
        "`phone` and `is_active` are optional."
    ),
)
async def create_user(
    data: UserCreate,
    svc: UserService = Depends(_svc),
) -> UserResponse:
    return await svc.create_user(data)


# ---------------------------------------------------------------------------
# PUT /api/v1/users/{user_id}  — full replace
# ---------------------------------------------------------------------------
@router.put(
    "/{user_id}",
    response_model=UserResponse,
    summary="Full update user",
    description="Replaces all editable fields. Supply all fields (same contract as POST).",
)
async def full_update_user(
    user_id: int,
    data: UserCreate,
    svc: UserService = Depends(_svc),
) -> UserResponse:
    patch = UserUpdate(**data.model_dump())
    return await svc.update_user(user_id, patch)


# ---------------------------------------------------------------------------
# PATCH /api/v1/users/{user_id}  — partial update
# ---------------------------------------------------------------------------
@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Partial update user",
    description="Updates only the supplied fields. At least one field is required.",
)
async def partial_update_user(
    user_id: int,
    data: UserUpdate,
    svc: UserService = Depends(_svc),
) -> UserResponse:
    return await svc.update_user(user_id, data)


# ---------------------------------------------------------------------------
# PATCH /api/v1/users/{user_id}/activate
# ---------------------------------------------------------------------------
@router.patch(
    "/{user_id}/activate",
    response_model=UserResponse,
    summary="Activate user",
    description="Sets `is_active = true` for the specified user (idempotent).",
)
async def activate_user(
    user_id: int,
    svc: UserService = Depends(_svc),
) -> UserResponse:
    return await svc.activate_user(user_id)


# ---------------------------------------------------------------------------
# PATCH /api/v1/users/{user_id}/deactivate
# ---------------------------------------------------------------------------
@router.patch(
    "/{user_id}/deactivate",
    response_model=UserResponse,
    summary="Deactivate user",
    description="Sets `is_active = false` for the specified user (soft delete, idempotent).",
)
async def deactivate_user(
    user_id: int,
    svc: UserService = Depends(_svc),
) -> UserResponse:
    return await svc.deactivate_user(user_id)


# ---------------------------------------------------------------------------
# DELETE /api/v1/users/{user_id}
# ---------------------------------------------------------------------------
@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete user",
    description="Permanently removes the user record from the database.",
)
async def delete_user(
    user_id: int,
    svc: UserService = Depends(_svc),
) -> None:
    await svc.delete_user(user_id)
