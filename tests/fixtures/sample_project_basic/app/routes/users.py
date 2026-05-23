"""User management API routes."""

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.user import User, UserCreate, UserUpdate
from app.services.user_service import UserService
from app.services.auth_service import AuthService

router = APIRouter(prefix="/users", tags=["users"])


def get_user_service() -> UserService:
    """Dependency injection for UserService."""
    from app.config import DATABASE_URL
    return UserService(DATABASE_URL)


@router.get("", response_model=list[User])
async def list_users(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    service: UserService = Depends(get_user_service),
):
    """List all users with pagination."""
    return service.list_users(page, per_page)


@router.get("/{user_id}", response_model=User)
async def get_user(
    user_id: int,
    service: UserService = Depends(get_user_service),
):
    """Get a single user by ID."""
    user = service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("", response_model=User, status_code=201)
async def create_user(
    data: UserCreate,
    service: UserService = Depends(get_user_service),
    auth: AuthService = Depends(),
):
    """Create a new user."""
    return service.create_user(data)


@router.patch("/{user_id}", response_model=User)
async def update_user(
    user_id: int,
    data: UserUpdate,
    service: UserService = Depends(get_user_service),
):
    """Update an existing user."""
    user = service.update_user(user_id, data)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user