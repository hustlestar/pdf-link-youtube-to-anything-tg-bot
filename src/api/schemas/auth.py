"""Authentication schemas for API."""

from pydantic import BaseModel, Field
from typing import Optional


class AppleSignInRequest(BaseModel):
    """Request body for Apple Sign In."""
    identity_token: str = Field(..., description="JWT identity token from Apple Sign In")
    display_name: Optional[str] = Field(None, description="User's display name from Apple")


class TelegramSignInRequest(BaseModel):
    """Request body for Telegram Login Widget authentication."""
    id: int = Field(..., description="Telegram user ID")
    first_name: Optional[str] = Field(None, description="User's first name")
    last_name: Optional[str] = Field(None, description="User's last name")
    username: Optional[str] = Field(None, description="Telegram username")
    photo_url: Optional[str] = Field(None, description="URL to user's profile photo")
    auth_date: int = Field(..., description="Unix timestamp of authentication")
    hash: str = Field(..., description="HMAC-SHA256 verification hash")


class UserResponse(BaseModel):
    """User information in auth responses."""
    user_id: int
    username: Optional[str] = None
    email: Optional[str] = None
    display_name: Optional[str] = None
    apple_id: Optional[str] = None
    has_telegram: bool = Field(description="Whether user has a linked Telegram account")
    language: str

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    """Response for successful authentication."""
    token: str = Field(description="JWT bearer token")
    user: UserResponse
