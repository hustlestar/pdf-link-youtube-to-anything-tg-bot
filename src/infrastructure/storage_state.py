"""Playwright storage-state (cookie) manager backed by PostgreSQL.

Storage states are rotated round-robin using ``SELECT ... FOR UPDATE
SKIP LOCKED`` so that concurrent workers never grab the same state
simultaneously.

The constructor accepts a raw ``asyncpg.Pool`` -- it does **not**
depend on ``DatabaseManager`` or any ORM.
"""

import json
import logging
from typing import Any, Optional

import asyncpg

logger = logging.getLogger(__name__)


class StorageStateManager:
    """Manages a pool of Playwright storage states stored in the database.

    The table layout expected is::

        CREATE TABLE storage_states (
            id          SERIAL PRIMARY KEY,
            data        JSONB NOT NULL,
            is_active   BOOLEAN NOT NULL DEFAULT TRUE,
            last_used_at TIMESTAMPTZ,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

    Args:
        db_pool: An ``asyncpg.Pool`` instance.
    """

    def __init__(self, db_pool: asyncpg.Pool) -> None:
        self._pool = db_pool

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_next_state(self) -> Optional[dict[str, Any]]:
        """Return the next active storage state using round-robin.

        The query atomically marks the row as "in-use" by updating
        ``last_used_at`` and uses ``FOR UPDATE SKIP LOCKED`` to prevent
        two callers from receiving the same row.

        Returns:
            A dict with keys ``id``, ``data``, ``is_active``,
            ``last_used_at``, ``created_at`` -- or ``None`` when no
            active states are available.
        """
        try:
            async with self._pool.acquire() as conn:
                row = await conn.fetchrow(
                    "UPDATE storage_states "
                    "SET last_used_at = NOW() "
                    "WHERE id = ("
                    "    SELECT id "
                    "    FROM storage_states "
                    "    WHERE is_active = TRUE "
                    "    ORDER BY last_used_at ASC NULLS FIRST "
                    "    LIMIT 1 "
                    "    FOR UPDATE SKIP LOCKED"
                    ") "
                    "RETURNING *"
                )
                if row is None:
                    logger.warning("No active storage states available")
                    return None

                result = dict(row)
                # asyncpg may return JSONB as a string; normalise to dict.
                if isinstance(result.get("data"), str):
                    result["data"] = json.loads(result["data"])
                return result
        except Exception:
            logger.exception("Failed to fetch next storage state")
            return None

    async def mark_state_dead(self, state_id: int) -> None:
        """Mark a storage state as inactive (expired / invalid).

        Args:
            state_id: Primary key of the ``storage_states`` row.
        """
        try:
            async with self._pool.acquire() as conn:
                await conn.execute(
                    "UPDATE storage_states SET is_active = FALSE WHERE id = $1",
                    state_id,
                )
            logger.warning("Marked storage state %d as dead", state_id)
        except Exception:
            logger.exception("Failed to mark storage state %d as dead", state_id)

    async def add_state(self, state_data: dict[str, Any]) -> int:
        """Insert a new active storage state.

        Args:
            state_data: Playwright storage-state dict (cookies + origins).

        Returns:
            The ``id`` of the newly created row.

        Raises:
            Exception: Propagated from asyncpg on DB errors.
        """
        try:
            async with self._pool.acquire() as conn:
                row = await conn.fetchrow(
                    "INSERT INTO storage_states (data, is_active, last_used_at) "
                    "VALUES ($1::jsonb, TRUE, NULL) "
                    "RETURNING id",
                    json.dumps(state_data, ensure_ascii=False),
                )
                state_id: int = row["id"]
                logger.info("Added new storage state with id=%d", state_id)
                return state_id
        except Exception:
            logger.exception("Failed to add storage state")
            raise

    async def get_stats(self) -> dict[str, int]:
        """Return basic statistics about the storage-state pool.

        Returns:
            ``{"total": <int>, "active": <int>}``
        """
        try:
            async with self._pool.acquire() as conn:
                total = await conn.fetchval("SELECT COUNT(*) FROM storage_states")
                active = await conn.fetchval(
                    "SELECT COUNT(*) FROM storage_states WHERE is_active = TRUE"
                )
                return {"total": total, "active": active}
        except Exception:
            logger.exception("Failed to get storage state stats")
            return {"total": 0, "active": 0}
