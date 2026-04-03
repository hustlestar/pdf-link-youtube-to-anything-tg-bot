"""Authentication service for JWT token management and user authentication."""

import hashlib
import hmac
import logging
import os
import time
from typing import Any, Dict, List, Optional

import httpx
import jwt

from core.database import DatabaseManager

logger = logging.getLogger(__name__)

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret-change-in-production")
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRY_SECONDS = 30 * 24 * 3600  # 30 days

# Apple public keys cache
_apple_keys_cache: Optional[Dict[str, Any]] = None
_apple_keys_fetched_at: float = 0
APPLE_KEYS_CACHE_TTL = 3600  # 1 hour


class AuthService:
    """Service for authentication, token management, and user lookup/creation."""

    def __init__(self, database: DatabaseManager, bot_token: Optional[str] = None):
        """Initialize auth service.

        Args:
            database: DatabaseManager instance for user operations
            bot_token: Telegram bot token for hash verification
        """
        self.db = database
        self.bot_token = bot_token or os.environ.get("TELEGRAM_BOT_TOKEN", "")

    def create_token(self, user_id: int, telegram_id: Optional[int] = None) -> str:
        """Create a JWT token for the given user.

        Args:
            user_id: Internal user_id (BigInteger PK)
            telegram_id: Optional Telegram user ID to embed in token

        Returns:
            Encoded JWT token string
        """
        now = int(time.time())
        payload = {
            "sub": str(user_id),
            "telegram_id": telegram_id,
            "exp": now + TOKEN_EXPIRY_SECONDS,
            "iat": now,
        }
        return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode a JWT token.

        Args:
            token: JWT token string

        Returns:
            Decoded token payload

        Raises:
            jwt.ExpiredSignatureError: If token has expired
            jwt.InvalidTokenError: If token is invalid
        """
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

    async def get_or_create_user_by_apple(
        self,
        apple_id: str,
        email: Optional[str] = None,
        display_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Find or create a user by Apple Sign In ID.

        For Apple-only users (no Telegram), we generate a deterministic
        user_id from the apple_id hash so it fits in the BigInteger PK
        without colliding with real Telegram IDs.

        Args:
            apple_id: Apple user identifier (sub claim from Apple JWT)
            email: Optional email from Apple Sign In
            display_name: Optional display name from Apple Sign In

        Returns:
            User dict from database
        """
        async with self.db._pool.acquire() as conn:
            # Check if user already exists by apple_id
            user = await conn.fetchrow(
                "SELECT * FROM users WHERE apple_id = $1", apple_id
            )

            if user:
                user_dict = dict(user)
                # Update email/display_name if provided and changed
                updates = []
                params: List[Any] = []
                param_idx = 1

                if email and user_dict.get("email") != email:
                    updates.append(f"email = ${param_idx}")
                    params.append(email)
                    param_idx += 1

                if display_name and user_dict.get("display_name") != display_name:
                    updates.append(f"display_name = ${param_idx}")
                    params.append(display_name)
                    param_idx += 1

                if updates:
                    updates.append(f"updated_at = NOW()")
                    params.append(user_dict["user_id"])
                    query = f"UPDATE users SET {', '.join(updates)} WHERE user_id = ${param_idx}"
                    await conn.execute(query, *params)
                    user = await conn.fetchrow(
                        "SELECT * FROM users WHERE apple_id = $1", apple_id
                    )
                    user_dict = dict(user)

                logger.info(f"Found existing Apple user: {user_dict['user_id']}")
                return user_dict

            # Generate a deterministic user_id from apple_id
            # Use a large offset to avoid collision with real Telegram IDs
            # Telegram IDs are typically < 10 billion
            hash_bytes = hashlib.sha256(apple_id.encode()).digest()
            generated_id = int.from_bytes(hash_bytes[:7], "big") | (1 << 56)

            # Ensure no collision (extremely unlikely but safe)
            existing = await conn.fetchrow(
                "SELECT user_id FROM users WHERE user_id = $1", generated_id
            )
            if existing:
                # Append a counter suffix if collision detected
                generated_id += 1

            await conn.execute(
                """
                INSERT INTO users (user_id, username, apple_id, email, display_name, language, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, 'en', NOW(), NOW())
                """,
                generated_id,
                display_name,
                apple_id,
                email,
                display_name,
            )

            user = await conn.fetchrow(
                "SELECT * FROM users WHERE user_id = $1", generated_id
            )
            logger.info(f"Created new Apple user: {generated_id} (apple_id={apple_id})")
            return dict(user)

    async def get_or_create_user_by_telegram(
        self, telegram_id: int, username: Optional[str] = None
    ) -> Dict[str, Any]:
        """Find or create a user by Telegram ID.

        Delegates to the existing DatabaseManager.ensure_user method
        for backward compatibility.

        Args:
            telegram_id: Telegram user ID
            username: Optional Telegram username

        Returns:
            User dict from database
        """
        return await self.db.ensure_user(
            user_id=telegram_id, username=username
        )

    async def link_telegram(
        self,
        user_id: int,
        telegram_id: int,
        username: Optional[str] = None,
    ) -> bool:
        """Link a Telegram account to an existing user.

        This is used when an Apple Sign In user wants to also link
        their Telegram account for bot functionality.

        Args:
            user_id: Existing user's user_id (PK)
            telegram_id: Telegram user ID to link
            username: Optional Telegram username

        Returns:
            True if linking succeeded, False if user not found
            or telegram_id already taken by another user
        """
        async with self.db._pool.acquire() as conn:
            # Check the target user exists
            user = await conn.fetchrow(
                "SELECT * FROM users WHERE user_id = $1", user_id
            )
            if not user:
                logger.warning(f"Link telegram failed: user {user_id} not found")
                return False

            # Check if telegram_id is already taken by a different user
            existing = await conn.fetchrow(
                "SELECT user_id FROM users WHERE user_id = $1 AND user_id != $2",
                telegram_id,
                user_id,
            )
            if existing:
                logger.warning(
                    f"Link telegram failed: telegram_id {telegram_id} "
                    f"already belongs to user {existing['user_id']}"
                )
                return False

            # For Apple-created users, we need to migrate their data
            # to the Telegram user_id since Telegram IDs are the real PK
            user_dict = dict(user)
            if user_dict.get("apple_id") and user_dict["user_id"] != telegram_id:
                # The user was created with a generated ID from Apple Sign In.
                # We need to update all FK references to point to the new telegram_id.
                # This is done within a transaction.
                async with conn.transaction():
                    old_id = user_dict["user_id"]

                    # Update all FK references from old_id to telegram_id
                    await conn.execute(
                        "UPDATE content_items SET user_id = $1 WHERE user_id = $2",
                        telegram_id, old_id,
                    )
                    await conn.execute(
                        "UPDATE processing_jobs SET user_id = $1 WHERE user_id = $2",
                        telegram_id, old_id,
                    )
                    await conn.execute(
                        "UPDATE bundles SET user_id = $1 WHERE user_id = $2",
                        telegram_id, old_id,
                    )
                    await conn.execute(
                        "UPDATE projects SET user_id = $1 WHERE user_id = $2",
                        telegram_id, old_id,
                    )

                    # Update the user's PK
                    await conn.execute(
                        """
                        UPDATE users
                        SET user_id = $1, username = COALESCE($2, username), updated_at = NOW()
                        WHERE user_id = $3
                        """,
                        telegram_id, username, old_id,
                    )

                logger.info(
                    f"Linked telegram {telegram_id} to user (migrated from {old_id})"
                )
            else:
                # User already has this telegram_id as PK, just update username
                if username:
                    await conn.execute(
                        "UPDATE users SET username = $1, updated_at = NOW() WHERE user_id = $2",
                        username, user_id,
                    )
                logger.info(f"Updated telegram info for user {user_id}")

            return True

    def verify_telegram_hash(self, data: Dict[str, Any]) -> bool:
        """Verify Telegram Login Widget authentication hash.

        Args:
            data: Dict containing Telegram auth data including 'hash' key

        Returns:
            True if hash is valid
        """
        if not self.bot_token:
            logger.error("Cannot verify Telegram hash: bot_token not configured")
            return False

        auth_hash = data.get("hash")
        if not auth_hash:
            return False

        # Build data-check-string per Telegram docs
        check_items = sorted(
            (k, v) for k, v in data.items() if k != "hash" and v is not None
        )
        data_check_string = "\n".join(f"{k}={v}" for k, v in check_items)

        secret_key = hashlib.sha256(self.bot_token.encode()).digest()
        computed_hash = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(computed_hash, auth_hash)

    async def verify_apple_identity_token(self, identity_token: str) -> Dict[str, Any]:
        """Verify an Apple Sign In identity token (JWT).

        Fetches Apple's public keys, verifies the JWT signature,
        and returns the decoded payload containing sub (apple_id) and email.

        Args:
            identity_token: JWT string from Apple Sign In

        Returns:
            Decoded JWT payload with 'sub' (apple_id) and optionally 'email'

        Raises:
            ValueError: If token verification fails
        """
        try:
            # Get Apple's public keys
            apple_keys = await self._get_apple_public_keys()

            # Decode header to find the key ID
            unverified_header = jwt.get_unverified_header(identity_token)
            kid = unverified_header.get("kid")

            if not kid:
                raise ValueError("Apple identity token missing kid in header")

            # Find the matching key
            matching_key = None
            for key_data in apple_keys.get("keys", []):
                if key_data.get("kid") == kid:
                    matching_key = key_data
                    break

            if not matching_key:
                # Refresh keys in case Apple rotated them
                apple_keys = await self._get_apple_public_keys(force_refresh=True)
                for key_data in apple_keys.get("keys", []):
                    if key_data.get("kid") == kid:
                        matching_key = key_data
                        break

            if not matching_key:
                raise ValueError(f"No matching Apple public key found for kid={kid}")

            # Convert JWK to PEM public key
            from jwt.algorithms import RSAAlgorithm

            public_key = RSAAlgorithm.from_jwk(matching_key)

            # Verify and decode the token
            payload = jwt.decode(
                identity_token,
                public_key,
                algorithms=["RS256"],
                audience=os.environ.get("APPLE_CLIENT_ID", ""),
                issuer="https://appleid.apple.com",
            )

            return payload

        except jwt.ExpiredSignatureError:
            raise ValueError("Apple identity token has expired")
        except jwt.InvalidTokenError as e:
            raise ValueError(f"Invalid Apple identity token: {e}")

    async def _get_apple_public_keys(
        self, force_refresh: bool = False
    ) -> Dict[str, Any]:
        """Fetch Apple's public keys for JWT verification.

        Uses a simple in-memory cache with TTL.

        Args:
            force_refresh: Force re-fetching keys even if cached

        Returns:
            Dict containing Apple's JWKS keys
        """
        global _apple_keys_cache, _apple_keys_fetched_at

        now = time.time()
        if (
            not force_refresh
            and _apple_keys_cache is not None
            and (now - _apple_keys_fetched_at) < APPLE_KEYS_CACHE_TTL
        ):
            return _apple_keys_cache

        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://appleid.apple.com/auth/keys", timeout=10.0
            )
            response.raise_for_status()
            _apple_keys_cache = response.json()
            _apple_keys_fetched_at = now

        logger.info("Fetched Apple public keys")
        return _apple_keys_cache
