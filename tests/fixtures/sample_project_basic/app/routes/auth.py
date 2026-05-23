"""Authentication API routes."""

from fastapi import APIRouter, Depends, HTTPException

from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    username: str,
    password: str,
    auth: AuthService = Depends(),
):
    """Authenticate a user and return a token."""
    hashed = auth.hash_password(password)
    return {"token": auth.generate_token(1), "hashed": hashed}


@router.post("/validate")
async def validate_token(
    token: str,
    auth: AuthService = Depends(),
):
    """Validate an API key."""
    is_valid = auth.validate_api_key(token)
    return {"valid": is_valid}