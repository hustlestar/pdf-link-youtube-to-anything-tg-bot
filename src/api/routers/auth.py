"""Authentication API endpoints."""

import logging
import time

from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import get_auth_service, get_current_user_id
from api.schemas.auth import (
    AppleSignInRequest,
    AuthResponse,
    TelegramSignInRequest,
    UserResponse,
)
from services.auth_service import AuthService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

# Maximum allowed age for Telegram auth_date (5 minutes)
TELEGRAM_AUTH_MAX_AGE_SECONDS = 300


def _build_user_response(user: dict) -> UserResponse:
    """Build a UserResponse from a database user dict.

    Args:
        user: User dict from database

    Returns:
        UserResponse schema instance
    """
    # Determine has_telegram: if the user has no apple_id, they are a Telegram user.
    # If they have an apple_id, check if user_id looks like a real Telegram ID
    # (generated IDs have bit 56 set, real Telegram IDs do not).
    has_telegram = user.get("apple_id") is None or user["user_id"] < (1 << 56)

    return UserResponse(
        user_id=user["user_id"],
        username=user.get("username"),
        email=user.get("email"),
        display_name=user.get("display_name"),
        apple_id=user.get("apple_id"),
        has_telegram=has_telegram,
        language=user.get("language", "en"),
    )


@router.post("/apple", response_model=AuthResponse)
async def apple_sign_in(
    data: AppleSignInRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Authenticate with Apple Sign In.

    - Verifies the Apple identity token JWT
    - Extracts apple_id (sub claim) and email
    - Creates or retrieves user account
    - Returns JWT bearer token
    """
    try:
        # Verify Apple identity token
        apple_payload = await auth_service.verify_apple_identity_token(
            data.identity_token
        )

        apple_id = apple_payload.get("sub")
        if not apple_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Apple identity token missing sub claim",
            )

        email = apple_payload.get("email")

        # Get or create user
        user = await auth_service.get_or_create_user_by_apple(
            apple_id=apple_id,
            email=email,
            display_name=data.display_name,
        )

        # Create JWT token
        token = auth_service.create_token(
            user_id=user["user_id"],
            telegram_id=user["user_id"] if user.get("apple_id") is None else None,
        )

        logger.info(f"Apple sign in successful for user {user['user_id']}")
        return AuthResponse(
            token=token,
            user=_build_user_response(user),
        )

    except ValueError as e:
        logger.warning(f"Apple sign in failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Apple sign in error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed",
        )


@router.post("/telegram", response_model=AuthResponse)
async def telegram_sign_in(
    data: TelegramSignInRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    """Authenticate with Telegram Login Widget.

    - Verifies HMAC-SHA256 hash using bot token
    - Checks auth_date is not stale
    - Creates or retrieves user account
    - Returns JWT bearer token
    """
    # Check auth_date freshness
    if abs(time.time() - data.auth_date) > TELEGRAM_AUTH_MAX_AGE_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram authentication data is too old",
        )

    # Build data dict for hash verification
    auth_data = {
        "id": data.id,
        "auth_date": data.auth_date,
        "hash": data.hash,
    }
    if data.first_name is not None:
        auth_data["first_name"] = data.first_name
    if data.last_name is not None:
        auth_data["last_name"] = data.last_name
    if data.username is not None:
        auth_data["username"] = data.username
    if data.photo_url is not None:
        auth_data["photo_url"] = data.photo_url

    # Verify hash
    if not auth_service.verify_telegram_hash(auth_data):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Telegram authentication hash",
        )

    try:
        # Get or create user
        user = await auth_service.get_or_create_user_by_telegram(
            telegram_id=data.id,
            username=data.username,
        )

        # Create JWT token
        token = auth_service.create_token(
            user_id=user["user_id"],
            telegram_id=data.id,
        )

        logger.info(f"Telegram sign in successful for user {data.id}")
        return AuthResponse(
            token=token,
            user=_build_user_response(user),
        )

    except Exception as e:
        logger.error(f"Telegram sign in error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed",
        )


@router.post("/link-telegram", response_model=AuthResponse)
async def link_telegram(
    data: TelegramSignInRequest,
    auth_service: AuthService = Depends(get_auth_service),
    user_id: int = Depends(get_current_user_id),
):
    """Link a Telegram account to an authenticated user.

    - Requires existing JWT authentication
    - Verifies Telegram Login Widget hash
    - Links Telegram account to the authenticated user
    - Returns updated user with new JWT token
    """
    # Check auth_date freshness
    if abs(time.time() - data.auth_date) > TELEGRAM_AUTH_MAX_AGE_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram authentication data is too old",
        )

    # Build data dict for hash verification
    auth_data = {
        "id": data.id,
        "auth_date": data.auth_date,
        "hash": data.hash,
    }
    if data.first_name is not None:
        auth_data["first_name"] = data.first_name
    if data.last_name is not None:
        auth_data["last_name"] = data.last_name
    if data.username is not None:
        auth_data["username"] = data.username
    if data.photo_url is not None:
        auth_data["photo_url"] = data.photo_url

    # Verify Telegram hash
    if not auth_service.verify_telegram_hash(auth_data):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Telegram authentication hash",
        )

    try:
        success = await auth_service.link_telegram(
            user_id=user_id,
            telegram_id=data.id,
            username=data.username,
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot link Telegram account. User not found or Telegram ID already in use.",
            )

        # Fetch updated user (user_id may have changed if migrated from generated ID)
        user = await auth_service.db.get_user(data.id)
        if not user:
            # Fallback to original user_id
            user = await auth_service.db.get_user(user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="User not found after linking",
            )

        # Issue new token with updated user_id
        token = auth_service.create_token(
            user_id=user["user_id"],
            telegram_id=data.id,
        )

        logger.info(f"Linked Telegram {data.id} to user {user['user_id']}")
        return AuthResponse(
            token=token,
            user=_build_user_response(user),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Link Telegram error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to link Telegram account",
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user(
    auth_service: AuthService = Depends(get_auth_service),
    user_id: int = Depends(get_current_user_id),
):
    """Get current authenticated user's profile.

    - Requires JWT authentication
    - Returns user information
    """
    user = await auth_service.db.get_user(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return _build_user_response(user)
