"""User business logic."""

from typing import Optional

from app.models.user import User, UserCreate, UserUpdate


class UserService:
    """Manages user CRUD operations."""

    def __init__(self, db_url: str):
        self.db_url = db_url
        self._users: dict[int, User] = {}

    def list_users(self, page: int = 1, per_page: int = 50) -> list[User]:
        """Return all users with pagination."""
        start = (page - 1) * per_page
        end = start + per_page
        users = list(self._users.values())
        return users[start:end]

    def get_user(self, user_id: int) -> Optional[User]:
        """Retrieve a single user by ID."""
        return self._users.get(user_id)

    def create_user(self, data: UserCreate) -> User:
        """Register a new user."""
        user_id = len(self._users) + 1
        user = User(id=user_id, username=data.username, email=data.email)
        self._users[user_id] = user
        return user

    def update_user(self, user_id: int, data: UserUpdate) -> Optional[User]:
        """Update an existing user's fields."""
        user = self._users.get(user_id)
        if not user:
            return None
        if data.username is not None:
            user.username = data.username
        if data.email is not None:
            user.email = data.email
        if data.is_active is not None:
            user.is_active = data.is_active
        return user