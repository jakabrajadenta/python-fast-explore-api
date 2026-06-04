import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

_PHONE_RE = re.compile(r"^[0-9+\-\s()]*$")
_USERNAME_RE = re.compile(r"^[a-z0-9_\-]+$")


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    """Schema for creating a new user. All required fields must be supplied."""

    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Unique login identifier (3–50 chars, lowercase alphanumeric / _ / -)",
        examples=["john_doe"],
    )
    email: EmailStr = Field(
        ...,
        description="Unique email address",
        examples=["john@example.com"],
    )
    full_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Display / full legal name",
        examples=["John Doe"],
    )
    phone: str = Field(
        default="",
        max_length=20,
        description="Optional phone number (digits, +, -, spaces allowed)",
        examples=["081200000001"],
    )
    is_active: bool = Field(
        default=True,
        description="Active status flag",
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        v = v.strip().lower()
        if not _USERNAME_RE.match(v):
            raise ValueError(
                "Username may only contain lowercase letters, digits, underscores, and hyphens"
            )
        return v

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("full_name must not be blank")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        v = v.strip()
        if v and not _PHONE_RE.match(v):
            raise ValueError("Phone may only contain digits, +, -, spaces, and parentheses")
        return v


class UserUpdate(BaseModel):
    """Schema for partial update (PATCH). All fields are optional."""

    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    is_active: Optional[bool] = None

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip().lower()
        if not _USERNAME_RE.match(v):
            raise ValueError(
                "Username may only contain lowercase letters, digits, underscores, and hyphens"
            )
        return v

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("full_name must not be blank")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if v and not _PHONE_RE.match(v):
            raise ValueError("Phone may only contain digits, +, -, spaces, and parentheses")
        return v

    @model_validator(mode="after")
    def at_least_one_field(self) -> "UserUpdate":
        if all(
            getattr(self, f) is None
            for f in ("username", "email", "full_name", "phone", "is_active")
        ):
            raise ValueError("At least one field must be provided for update")
        return self


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    phone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    data: list[UserResponse]
