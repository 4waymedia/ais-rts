"""Authentication and authorization logic."""

import hashlib
import secrets

from app.config import API_KEY


class AuthService:
    """Handles user authentication and API key validation."""

    def __init__(self, api_key: str = API_KEY):
        self.api_key = api_key

    def validate_api_key(self, key: str) -> bool:
        """Check if the provided API key matches the configured key."""
        return secrets.compare_digest(key, self.api_key)

    def hash_password(self, password: str) -> str:
        """Hash a password using SHA-256."""
        return hashlib.sha256(password.encode()).hexdigest()

    def verify_password(self, password: str, hashed: str) -> bool:
        """Verify a password against a stored hash."""
        return self.hash_password(password) == hashed

    def generate_token(self, user_id: int) -> str:
        """Generate a simple session token."""
        return secrets.token_hex(32)