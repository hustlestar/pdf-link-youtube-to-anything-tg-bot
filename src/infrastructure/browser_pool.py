"""Optional Playwright browser pool.

Manages a configurable number of headless browser instances with
periodic rotation and health checks.  If Playwright is not installed
the module still imports successfully -- ``BrowserPool.is_available()``
returns ``False`` and the rest of the application can skip browser-
dependent code paths.

Usage::

    if BrowserPool.is_available():
        pool = BrowserPool(pool_size=2)
        await pool.start()
        ctx = await pool.acquire()
        try:
            page = await ctx.new_page()
            ...
        finally:
            await pool.release(ctx)
        await pool.stop()
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Conditional Playwright import
# ---------------------------------------------------------------------------
try:
    from playwright.async_api import (
        BrowserContext,
        Browser,
        Playwright,
        async_playwright,
    )

    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    _PLAYWRIGHT_AVAILABLE = False
    # Define placeholder types so the rest of the module parses.
    BrowserContext = Any  # type: ignore[assignment,misc]
    Browser = Any  # type: ignore[assignment,misc]
    Playwright = Any  # type: ignore[assignment,misc]


# ---------------------------------------------------------------------------
# Internal representation of a single browser slot in the pool
# ---------------------------------------------------------------------------
@dataclass
class _BrowserSlot:
    """Internal bookkeeping for one browser in the pool."""

    slot_id: str
    browser: Optional[Any] = None  # playwright Browser
    playwright: Optional[Any] = None  # playwright Playwright instance
    created_at: Optional[datetime] = None
    is_healthy: bool = False
    last_error: Optional[str] = None
    active_contexts: list[Any] = field(default_factory=list)


class BrowserPool:
    """Pool of Playwright browser instances with rotation and health checks.

    Args:
        pool_size: Number of browser instances to maintain.
        headless: Run browsers in headless mode.
        rotation_minutes: Restart each browser after this many minutes.
        health_check_minutes: Interval between health-check sweeps.
        browser_type: Playwright browser engine (``"chromium"``,
            ``"firefox"``, ``"webkit"``).
        storage_state: Optional Playwright storage-state dict to seed
            each new browser context with (cookies, localStorage).
    """

    def __init__(
        self,
        pool_size: int = 2,
        headless: bool = True,
        rotation_minutes: int = 60,
        health_check_minutes: int = 5,
        browser_type: str = "chromium",
        storage_state: Optional[dict[str, Any]] = None,
    ) -> None:
        if not _PLAYWRIGHT_AVAILABLE:
            raise RuntimeError(
                "Playwright is not installed. Install it with: "
                "pip install playwright && python -m playwright install"
            )

        self._pool_size = pool_size
        self._headless = headless
        self._rotation_minutes = rotation_minutes
        self._health_check_minutes = health_check_minutes
        self._browser_type = browser_type
        self._storage_state = storage_state

        self._slots: list[_BrowserSlot] = []
        self._lock = asyncio.Lock()
        self._round_robin_index = 0

        # Background tasks
        self._rotation_tasks: list[asyncio.Task[None]] = []
        self._health_check_task: Optional[asyncio.Task[None]] = None
        self._running = False

    # ------------------------------------------------------------------
    # Class-level availability check
    # ------------------------------------------------------------------

    @classmethod
    def is_available(cls) -> bool:
        """Return ``True`` if Playwright is importable."""
        return _PLAYWRIGHT_AVAILABLE

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Launch browser instances and start background maintenance."""
        if self._running:
            logger.warning("BrowserPool.start() called but pool is already running")
            return

        logger.info(
            "Starting browser pool: size=%d, headless=%s, rotation=%dm",
            self._pool_size,
            self._headless,
            self._rotation_minutes,
        )

        for i in range(self._pool_size):
            slot = _BrowserSlot(slot_id=f"browser_{i}")
            await self._launch_slot(slot)
            self._slots.append(slot)

        self._running = True
        self._start_background_tasks()

        healthy = sum(1 for s in self._slots if s.is_healthy)
        logger.info(
            "Browser pool started: %d/%d healthy", healthy, self._pool_size
        )

    async def stop(self) -> None:
        """Shut down all browsers and cancel background tasks."""
        logger.info("Stopping browser pool")
        self._running = False

        # Cancel background tasks
        if self._health_check_task is not None:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass
            self._health_check_task = None

        for task in self._rotation_tasks:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._rotation_tasks.clear()

        # Shut down slots
        for slot in self._slots:
            await self._shutdown_slot(slot)
        self._slots.clear()

        logger.info("Browser pool stopped")

    # ------------------------------------------------------------------
    # Acquire / Release
    # ------------------------------------------------------------------

    async def acquire(self) -> "BrowserContext":
        """Get a new ``BrowserContext`` from a healthy browser.

        The context is created on a round-robin selected healthy browser.
        Callers **must** call :meth:`release` when finished.

        Raises:
            RuntimeError: If no healthy browser is available.
        """
        async with self._lock:
            healthy_slots = [s for s in self._slots if s.is_healthy and s.browser]
            if not healthy_slots:
                raise RuntimeError("No healthy browser instances available in the pool")

            slot = healthy_slots[self._round_robin_index % len(healthy_slots)]
            self._round_robin_index += 1

        context_options: dict[str, Any] = {}
        if self._storage_state is not None:
            context_options["storage_state"] = self._storage_state

        context = await slot.browser.new_context(**context_options)

        async with self._lock:
            slot.active_contexts.append(context)

        logger.debug(
            "Acquired context from slot %s (active contexts: %d)",
            slot.slot_id,
            len(slot.active_contexts),
        )
        return context

    async def release(self, context: "BrowserContext") -> None:
        """Return a browser context to the pool (closes it).

        Args:
            context: The context previously obtained via :meth:`acquire`.
        """
        try:
            await context.close()
        except Exception:
            logger.exception("Error closing browser context during release")

        async with self._lock:
            for slot in self._slots:
                if context in slot.active_contexts:
                    slot.active_contexts.remove(context)
                    logger.debug(
                        "Released context back to slot %s (active contexts: %d)",
                        slot.slot_id,
                        len(slot.active_contexts),
                    )
                    return

        logger.warning("Released context was not tracked by any slot")

    # ------------------------------------------------------------------
    # Internal: slot lifecycle
    # ------------------------------------------------------------------

    async def _launch_slot(self, slot: _BrowserSlot) -> None:
        """Launch Playwright + browser for a single slot."""
        try:
            pw = await async_playwright().start()
            launcher = getattr(pw, self._browser_type, pw.chromium)
            browser = await launcher.launch(headless=self._headless)

            slot.playwright = pw
            slot.browser = browser
            slot.created_at = datetime.now(tz=timezone.utc)
            slot.is_healthy = True
            slot.last_error = None

            logger.info("Launched browser slot %s", slot.slot_id)
        except Exception as exc:
            slot.is_healthy = False
            slot.last_error = str(exc)
            logger.exception("Failed to launch browser slot %s", slot.slot_id)

    async def _shutdown_slot(self, slot: _BrowserSlot) -> None:
        """Gracefully close a browser slot."""
        try:
            # Close any remaining contexts
            for ctx in list(slot.active_contexts):
                try:
                    await ctx.close()
                except Exception:
                    pass
            slot.active_contexts.clear()

            if slot.browser is not None:
                await slot.browser.close()
                slot.browser = None

            if slot.playwright is not None:
                await slot.playwright.stop()
                slot.playwright = None

            slot.is_healthy = False
            logger.info("Shut down browser slot %s", slot.slot_id)
        except Exception as exc:
            logger.exception("Error shutting down browser slot %s", slot.slot_id)
            slot.last_error = str(exc)

    async def _rotate_slot(self, slot: _BrowserSlot) -> None:
        """Replace a browser slot with a fresh instance."""
        async with self._lock:
            logger.info("Rotating browser slot %s", slot.slot_id)
            await self._shutdown_slot(slot)
            await self._launch_slot(slot)

    # ------------------------------------------------------------------
    # Background tasks
    # ------------------------------------------------------------------

    def _start_background_tasks(self) -> None:
        """Kick off periodic rotation and health-check loops."""
        rotation_interval = (self._rotation_minutes * 60) / max(1, self._pool_size)

        for i, slot in enumerate(self._slots):
            initial_delay = i * rotation_interval
            task = asyncio.create_task(
                self._rotation_loop(slot, initial_delay),
                name=f"browser-rotation-{slot.slot_id}",
            )
            self._rotation_tasks.append(task)

        self._health_check_task = asyncio.create_task(
            self._health_check_loop(),
            name="browser-health-check",
        )

    async def _rotation_loop(self, slot: _BrowserSlot, initial_delay: float) -> None:
        """Periodically restart a single browser slot."""
        try:
            await asyncio.sleep(initial_delay)
            while self._running:
                await asyncio.sleep(self._rotation_minutes * 60)
                if not self._running:
                    break
                await self._rotate_slot(slot)
        except asyncio.CancelledError:
            logger.debug("Rotation loop cancelled for slot %s", slot.slot_id)

    async def _health_check_loop(self) -> None:
        """Periodically verify that every browser slot is responsive."""
        try:
            while self._running:
                await asyncio.sleep(self._health_check_minutes * 60)
                if not self._running:
                    break
                await self._run_health_checks()
        except asyncio.CancelledError:
            logger.debug("Health-check loop cancelled")

    async def _run_health_checks(self) -> None:
        """Check every slot and restart unhealthy ones."""
        logger.info("Running browser health checks")
        unhealthy: list[_BrowserSlot] = []

        async with self._lock:
            for slot in self._slots:
                healthy = await self._check_slot_health(slot)
                if not healthy:
                    unhealthy.append(slot)

        for slot in unhealthy:
            logger.warning(
                "Restarting unhealthy browser slot %s (last error: %s)",
                slot.slot_id,
                slot.last_error,
            )
            await self._rotate_slot(slot)

        healthy_count = sum(1 for s in self._slots if s.is_healthy)
        logger.info(
            "Health check complete: %d/%d healthy", healthy_count, len(self._slots)
        )

    @staticmethod
    async def _check_slot_health(slot: _BrowserSlot) -> bool:
        """Return ``True`` if the browser in *slot* is responsive."""
        if slot.browser is None:
            slot.is_healthy = False
            slot.last_error = "Browser not initialized"
            return False

        try:
            # Lightweight probe: open and immediately close a page.
            context = await slot.browser.new_context()
            page = await context.new_page()
            await page.close()
            await context.close()
            slot.is_healthy = True
            slot.last_error = None
            return True
        except Exception as exc:
            slot.is_healthy = False
            slot.last_error = str(exc)
            return False

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def get_status(self) -> dict[str, Any]:
        """Return a summary of the pool state (useful for health endpoints)."""
        return {
            "running": self._running,
            "pool_size": self._pool_size,
            "slots": [
                {
                    "slot_id": slot.slot_id,
                    "is_healthy": slot.is_healthy,
                    "active_contexts": len(slot.active_contexts),
                    "created_at": slot.created_at.isoformat() if slot.created_at else None,
                    "last_error": slot.last_error,
                }
                for slot in self._slots
            ],
        }
