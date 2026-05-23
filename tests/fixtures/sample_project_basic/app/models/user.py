"""User data model."""

from pydantic import BaseModel, EmailStr


class User(BaseModel):
    """Represents a user in the system."""

    id: int
    username: str
    email: EmailStr
    is_active: bool = True
    is_admin: bool = False


class UserCreate(BaseModel):
    """Request model for creating a user."""

    username: str
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    """Request model for updating a user."""

    username: str | None = None
    email: EmailStr | None = None
    is_active: bool | None = None