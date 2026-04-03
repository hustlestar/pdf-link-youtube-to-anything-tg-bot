"""Instagram extraction backend using Playwright via BrowserPool.

Adapted from reel-post-saver's BrowserDownloader and
AsyncInstagramPlaywrightClient.  This is the last-resort fallback
that can handle login-walled content when cookies are loaded into
the browser context.
"""

import asyncio
import logging
import random
import time
from typing import Any, Optional

from extractors.base import ContentExtractor, ExtractionResult, MediaItem
from extractors.media_utils import stream_download
from infrastructure.browser_pool import BrowserPool

logger = logging.getLogger(__name__)

# Conditional stealth import -- not every environment has playwright-stealth.
try:
    from playwright_stealth import stealth_async  # type: ignore[import-untyped]

    _STEALTH_AVAILABLE = True
except ImportError:
    try:
        from playwright_stealth import Stealth  # type: ignore[import-untyped]

        _stealth_instance = Stealth()
        _STEALTH_AVAILABLE = True
    except ImportError:
        _STEALTH_AVAILABLE = False


class BrowserBackend(ContentExtractor):
    """Extract Instagram content by automating a headless browser.

    This backend acquires a ``BrowserContext`` from the shared
    :class:`BrowserPool`, navigates to the Instagram post, and
    extracts the caption + media from the rendered DOM.

    It is the slowest backend and is used only when yt-dlp and
    instaloader both fail.

    Args:
        browser_pool: The shared :class:`BrowserPool` instance.
            If ``None`` the backend reports itself as unavailable.
    """

    def __init__(self, browser_pool: Optional[BrowserPool] = None) -> None:
        self._browser_pool = browser_pool

    def get_name(self) -> str:
        return "browser-instagram"

    def supports_url(self, url: str) -> bool:
        return True

    async def check_availability(self) -> bool:
        if self._browser_pool is None:
            return False
        return BrowserPool.is_available()

    # ------------------------------------------------------------------
    # Core extraction
    # ------------------------------------------------------------------

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        if self._browser_pool is None:
            raise RuntimeError("BrowserPool is not configured")

        shortcode: Optional[str] = kwargs.get("shortcode")
        start = time.monotonic()
        logger.info("[%s] Starting browser extraction for %s", self.get_name(), url)

        context = await self._browser_pool.acquire()
        try:
            page = await context.new_page()
            await self._apply_stealth(page, context)

            await page.goto(url, referer="https://www.instagram.com/")
            await self._human_delay(page, lower_ms=3000, upper_ms=6000)

            # Dismiss common Instagram modals
            await self._dismiss_dialogs(page)

            caption = await self._extract_caption(page, url)
            media_items = await self._extract_media(page, url)

            elapsed = time.monotonic() - start
            logger.info(
                "[%s] Browser extraction complete in %.2fs: %d media items, caption=%d chars",
                self.get_name(),
                elapsed,
                len(media_items),
                len(caption),
            )

            is_carousel = len(media_items) > 1

            return ExtractionResult(
                text=caption or None,
                media_items=media_items,
                metadata={
                    "url": url,
                    "author": "",
                    "shortcode": shortcode,
                    "is_carousel": is_carousel,
                    "media_count": len(media_items),
                    "caption": caption,
                },
                source_url=url,
                source_type="instagram",
                extraction_method=self.get_name(),
                is_carousel=is_carousel,
            )
        finally:
            await self._browser_pool.release(context)

    # ------------------------------------------------------------------
    # DOM extraction helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def _extract_caption(page: Any, url: str) -> str:
        """Extract the post caption from the page DOM."""
        selectors = [
            "section > main > div > div > div > div span > div > span",
            "article div span[dir='auto']",
            "meta[property='og:description']",
        ]

        for selector in selectors:
            try:
                if selector.startswith("meta"):
                    el = await page.query_selector(selector)
                    if el:
                        content = await el.get_attribute("content")
                        if content:
                            return content.strip()
                else:
                    el = await page.query_selector(selector)
                    if el:
                        text = await el.inner_text(timeout=3000)
                        if text and text.strip():
                            return text.strip()
            except Exception:
                continue

        logger.warning("[browser-instagram] Could not extract caption from %s", url)
        return ""

    @staticmethod
    async def _extract_media(page: Any, url: str) -> list[MediaItem]:
        """Extract media (video / image) from the rendered page."""
        items: list[MediaItem] = []

        # Try video first
        video_els = await page.query_selector_all("video")
        for idx, video_el in enumerate(video_els):
            try:
                src = await video_el.get_attribute("src")
                if src:
                    data = await stream_download(src)
                    if data is not None:
                        items.append(MediaItem(data=data, media_type="video", extension="mp4", index=idx))
            except Exception as exc:
                logger.warning("[browser-instagram] Failed to download video %d: %s", idx, exc)

        if items:
            return items

        # Fallback to images (srcset images are typically the content images)
        img_els = await page.query_selector_all("img[srcset]")
        for idx, img_el in enumerate(img_els):
            try:
                src = await img_el.get_attribute("src")
                if src:
                    data = await stream_download(src)
                    if data is not None:
                        items.append(MediaItem(data=data, media_type="image", extension="jpg", index=idx))
            except Exception as exc:
                logger.warning("[browser-instagram] Failed to download image %d: %s", idx, exc)

        return items

    # ------------------------------------------------------------------
    # Stealth & anti-detection
    # ------------------------------------------------------------------

    @staticmethod
    async def _apply_stealth(page: Any, context: Any) -> None:
        """Apply playwright-stealth evasions if the library is available."""
        if not _STEALTH_AVAILABLE:
            return
        try:
            # New API (playwright-stealth >= 1.0): stealth_async is a module-level function.
            await stealth_async(page)  # type: ignore[possibly-undefined]
        except (NameError, TypeError):
            try:
                # Old API: Stealth instance with apply_stealth_async.
                await _stealth_instance.apply_stealth_async(context)  # type: ignore[name-defined,possibly-undefined]
            except Exception:
                pass
        except Exception:
            pass

    @staticmethod
    async def _human_delay(page: Any, lower_ms: int = 1000, upper_ms: int = 5000) -> None:
        """Simulate human-like delay with random mouse movement."""
        duration_ms = random.randint(lower_ms, upper_ms)
        end_time = time.monotonic() + duration_ms / 1000.0
        viewport = page.viewport_size or {"width": 1280, "height": 720}

        while time.monotonic() < end_time:
            x = random.randint(0, viewport["width"])
            y = random.randint(0, viewport["height"])
            await page.mouse.move(x, y)
            await page.wait_for_timeout(random.randint(100, 500))

    @staticmethod
    async def _dismiss_dialogs(page: Any) -> None:
        """Dismiss cookie and notification dialogs if they appear."""
        dialog_selectors = [
            ('div[role="dialog"] button:has-text("Allow all cookies")', "cookie"),
            ('div[role="dialog"] button:has-text("Not Now")', "notification"),
        ]
        for selector, label in dialog_selectors:
            try:
                el = await page.wait_for_selector(selector, timeout=3000)
                if el:
                    await el.click()
                    logger.info("[browser-instagram] Dismissed %s dialog", label)
            except Exception:
                pass
