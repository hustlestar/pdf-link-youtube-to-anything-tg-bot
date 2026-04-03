"""Instagram extraction backend using yt-dlp.

Adapted from reel-post-saver's YtDlpDownloader.  Downloads media to
temporary files to avoid holding large videos in memory.
"""

import asyncio
import logging
import os
import tempfile
import time
from typing import Any, Optional

from extractors.base import ContentExtractor, ExtractionResult, MediaItem
from extractors.media_utils import (
    DEFAULT_USER_AGENT,
    detect_media_type,
    extension_for_type,
    stream_download,
)
from infrastructure.cookie_converter import playwright_to_netscape
from infrastructure.storage_state import StorageStateManager

logger = logging.getLogger(__name__)

_DEFAULT_HTTP_HEADERS = {
    "User-Agent": DEFAULT_USER_AGENT,
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;"
        "q=0.9,image/avif,image/webp,image/apng,*/*;"
        "q=0.8,application/signed-exchange;v=b3;q=0.7"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


class YtDlpInstagramBackend(ContentExtractor):
    """Extract Instagram content using yt-dlp.

    This is the fastest backend and should be tried first in the chain.

    Args:
        storage_state_manager: Optional cookie manager.  When provided the
            backend converts Playwright cookies to Netscape format and
            passes them to yt-dlp's ``cookiefile`` option.
        user_agent: Override the default User-Agent header.
    """

    def __init__(
        self,
        storage_state_manager: Optional[StorageStateManager] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        self._storage_state_manager = storage_state_manager
        self._user_agent = user_agent or DEFAULT_USER_AGENT
        self._yt_dlp_available: Optional[bool] = None

    def get_name(self) -> str:
        return "yt-dlp-instagram"

    def supports_url(self, url: str) -> bool:
        # Delegated via the parent InstagramExtractor chain.
        return True

    async def check_availability(self) -> bool:
        if self._yt_dlp_available is None:
            try:
                import yt_dlp  # noqa: F401

                self._yt_dlp_available = True
            except ImportError:
                self._yt_dlp_available = False
        return self._yt_dlp_available

    # ------------------------------------------------------------------
    # Core extraction
    # ------------------------------------------------------------------

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        start = time.monotonic()
        logger.info("[%s] Starting extraction for %s", self.get_name(), url)

        cookie_file_path: Optional[str] = None
        try:
            cookie_file_path = await self._prepare_cookie_file()

            info = await self._extract_info(url, cookie_file_path)
            if info is None:
                raise RuntimeError("yt-dlp returned no info for URL")

            description = info.get("description") or info.get("title") or ""
            shortcode = kwargs.get("shortcode")
            author = info.get("uploader") or info.get("channel") or ""

            # Carousel detection
            entries = info.get("entries")
            is_carousel = bool(entries)

            if is_carousel:
                media_items = await self._download_carousel(entries, info)
            else:
                media_items = await self._download_single(info)

            elapsed = time.monotonic() - start
            logger.info(
                "[%s] Extraction complete in %.2fs: %d media items, caption=%d chars",
                self.get_name(),
                elapsed,
                len(media_items),
                len(description),
            )

            return ExtractionResult(
                text=description or None,
                media_items=media_items,
                metadata={
                    "url": url,
                    "author": author,
                    "shortcode": shortcode,
                    "is_carousel": is_carousel,
                    "media_count": len(media_items),
                    "caption": description,
                },
                source_url=url,
                source_type="instagram",
                extraction_method=self.get_name(),
                is_carousel=is_carousel,
            )
        finally:
            self._cleanup_cookie_file(cookie_file_path)

    # ------------------------------------------------------------------
    # yt-dlp info extraction (runs in thread executor)
    # ------------------------------------------------------------------

    async def _extract_info(self, url: str, cookie_file_path: Optional[str]) -> Optional[dict[str, Any]]:
        import yt_dlp

        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "format": "best",
            "http_headers": {
                "User-Agent": self._user_agent,
                **{k: v for k, v in _DEFAULT_HTTP_HEADERS.items() if k != "User-Agent"},
            },
        }
        if cookie_file_path:
            opts["cookiefile"] = cookie_file_path

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._extract_info_sync, url, opts, yt_dlp)

    @staticmethod
    def _extract_info_sync(url: str, opts: dict[str, Any], yt_dlp_module: Any) -> Optional[dict[str, Any]]:
        try:
            with yt_dlp_module.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)
        except Exception as exc:
            logger.error("yt-dlp extract_info failed: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Media download helpers
    # ------------------------------------------------------------------

    async def _download_single(self, info: dict[str, Any]) -> list[MediaItem]:
        """Download a single media item from yt-dlp info dict."""
        media_url = info.get("url")

        # Fallback: thumbnail URL (e.g. for image-only posts)
        if not media_url:
            thumbnails = info.get("thumbnails") or []
            if thumbnails:
                media_url = thumbnails[-1].get("url")
                logger.info("[%s] Using thumbnail URL as media source", self.get_name())

        if not media_url:
            logger.warning("[%s] No media URL found in info dict", self.get_name())
            return []

        media_type = detect_media_type(info)
        ext = extension_for_type(media_type, info)
        headers = info.get("http_headers") or {}

        data = await stream_download(media_url, headers=headers)
        if data is None:
            return []

        return [MediaItem(data=data, media_type=media_type, extension=ext, index=0)]

    async def _download_carousel(self, entries: list[dict[str, Any]], parent_info: dict[str, Any]) -> list[MediaItem]:
        """Download all items from a carousel (playlist) info dict."""
        logger.info("[%s] Downloading carousel with %d entries", self.get_name(), len(entries))
        items: list[MediaItem] = []

        for idx, entry in enumerate(entries):
            media_url = entry.get("url")
            if not media_url:
                thumbnails = entry.get("thumbnails") or []
                if thumbnails:
                    media_url = thumbnails[-1].get("url")

            if not media_url:
                logger.warning("[%s] No URL for carousel item %d, skipping", self.get_name(), idx)
                continue

            media_type = detect_media_type(entry)
            ext = extension_for_type(media_type, entry)
            headers = entry.get("http_headers") or parent_info.get("http_headers") or {}

            data = await stream_download(media_url, headers=headers)
            if data is not None:
                items.append(MediaItem(data=data, media_type=media_type, extension=ext, index=idx))
                logger.info("[%s] Downloaded carousel item %d/%d", self.get_name(), idx + 1, len(entries))

        if not items:
            raise RuntimeError("Failed to download any carousel items via yt-dlp")

        return items

    # ------------------------------------------------------------------
    # Cookie helpers
    # ------------------------------------------------------------------

    async def _prepare_cookie_file(self) -> Optional[str]:
        """Fetch a storage state from the manager and write a Netscape cookie file."""
        if self._storage_state_manager is None:
            return None

        state = await self._storage_state_manager.get_next_state()
        if state is None:
            return None

        cookies = state.get("data", {}).get("cookies", [])
        if not cookies:
            return None

        netscape_text = playwright_to_netscape(cookies)
        fd, path = tempfile.mkstemp(suffix=".txt", prefix="ig_cookies_")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(netscape_text)
            logger.info("[%s] Prepared cookie file from storage state id=%s", self.get_name(), state.get("id"))
            return path
        except Exception:
            os.close(fd)
            if os.path.exists(path):
                os.unlink(path)
            return None

    @staticmethod
    def _cleanup_cookie_file(path: Optional[str]) -> None:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except OSError:
                pass
