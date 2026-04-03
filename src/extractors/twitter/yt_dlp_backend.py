"""Twitter/X extraction backend using yt-dlp.

Best for video tweets. Falls back to thumbnail extraction for photo tweets.
Adapted from reel-post-saver-tg-bot YtDlpDownloader with Twitter-specific config.
"""

import asyncio
import logging
from typing import Any, Optional

from extractors.base import ContentExtractor, ExtractionResult, MediaItem
from extractors.media_utils import DEFAULT_USER_AGENT, detect_media_type, extension_for_type

logger = logging.getLogger(__name__)

_YT_DLP_AVAILABLE: Optional[bool] = None


def _check_yt_dlp_import() -> bool:
    """Check whether yt-dlp can be imported. Cached after first call."""
    global _YT_DLP_AVAILABLE
    if _YT_DLP_AVAILABLE is None:
        try:
            import yt_dlp  # noqa: F401

            _YT_DLP_AVAILABLE = True
        except ImportError:
            _YT_DLP_AVAILABLE = False
    return _YT_DLP_AVAILABLE


class YtDlpTwitterBackend(ContentExtractor):
    """Extracts Twitter/X content (primarily video tweets) via yt-dlp."""

    def __init__(self, user_agent: Optional[str] = None) -> None:
        self._user_agent = user_agent or DEFAULT_USER_AGENT
        self._ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "format": "best",
            "http_headers": {
                "User-Agent": self._user_agent,
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;q=0.9,"
                    "image/avif,image/webp,image/apng,*/*;q=0.8,"
                    "application/signed-exchange;v=b3;q=0.7"
                ),
                "Accept-Language": "en-US,en;q=0.9",
            },
        }

    def get_name(self) -> str:
        return "yt-dlp-twitter"

    def supports_url(self, url: str) -> bool:
        lower = url.lower()
        return ("twitter.com/" in lower or "x.com/" in lower) and "/status/" in lower

    async def check_availability(self) -> bool:
        return _check_yt_dlp_import()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _extract_info_sync(self, url: str) -> Optional[dict[str, Any]]:
        """Run yt-dlp info extraction synchronously (called via executor)."""
        import yt_dlp

        try:
            with yt_dlp.YoutubeDL(self._ydl_opts) as ydl:
                return ydl.extract_info(url, download=False)
        except Exception as exc:
            logger.warning("yt-dlp info extraction failed for %s: %s", url, exc)
            return None

    async def _get_info(self, url: str) -> Optional[dict[str, Any]]:
        """Fetch yt-dlp info dict in a background thread."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._extract_info_sync, url)

    async def _download_bytes(self, media_url: str, headers: dict[str, str]) -> Optional[bytes]:
        """Download media bytes from a direct URL via aiohttp."""
        import aiohttp

        timeout = aiohttp.ClientTimeout(total=60)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(media_url, headers=headers) as resp:
                    if resp.status == 200:
                        return await resp.read()
                    logger.warning(
                        "Failed to download media from %s: HTTP %d", media_url, resp.status
                    )
                    return None
        except Exception as exc:
            logger.warning("Error downloading media from %s: %s", media_url, exc)
            return None

    def _resolve_media_url(self, info: dict[str, Any]) -> Optional[str]:
        """Extract a downloadable media URL from a yt-dlp info dict."""
        media_url = info.get("url")
        if media_url:
            return media_url

        # Photo tweets may lack a direct 'url' but have thumbnails
        thumbnails = info.get("thumbnails") or []
        if thumbnails:
            url = thumbnails[-1].get("url")
            if url:
                logger.info("Using thumbnail URL as media source (photo tweet)")
                return url

        return None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        logger.info("Attempting Twitter extraction via yt-dlp for %s", url)

        info = await self._get_info(url)
        if info is None:
            raise RuntimeError(f"yt-dlp failed to extract info for {url}")

        tweet_text = info.get("description") or info.get("title") or ""

        # Carousel (multi-entry) handling
        entries = info.get("entries")
        if entries:
            media_items = await self._extract_carousel(entries, info)
        else:
            media_items = await self._extract_single(info)

        is_carousel = len(media_items) > 1

        return ExtractionResult(
            text=tweet_text,
            media_items=media_items,
            metadata={
                "url": url,
                "author": info.get("uploader") or info.get("uploader_id") or "",
                "tweet_id": info.get("id") or "",
                "has_media": len(media_items) > 0,
                "media_count": len(media_items),
            },
            source_url=url,
            source_type="twitter",
            extraction_method=self.get_name(),
            is_carousel=is_carousel,
        )

    async def _extract_single(self, info: dict[str, Any]) -> list[MediaItem]:
        """Download a single media item from the info dict."""
        media_url = self._resolve_media_url(info)
        if not media_url:
            # Text-only tweet -- perfectly valid, just no media
            return []

        headers = info.get("http_headers") or {}
        data = await self._download_bytes(media_url, headers)
        if data is None:
            return []

        media_type = detect_media_type(info)
        ext = extension_for_type(media_type, info)
        duration = info.get("duration")

        return [
            MediaItem(
                data=data,
                media_type=media_type,
                extension=ext,
                index=0,
                duration=float(duration) if duration is not None else None,
            )
        ]

    async def _extract_carousel(
        self, entries: list[dict[str, Any]], parent_info: dict[str, Any]
    ) -> list[MediaItem]:
        """Download all items from a multi-entry (carousel) tweet."""
        import aiohttp

        media_items: list[MediaItem] = []
        timeout = aiohttp.ClientTimeout(total=60)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            for idx, entry in enumerate(entries):
                media_url = self._resolve_media_url(entry)
                if not media_url:
                    logger.warning("No URL found for carousel item %d", idx)
                    continue

                headers = entry.get("http_headers") or parent_info.get("http_headers") or {}
                try:
                    async with session.get(media_url, headers=headers) as resp:
                        if resp.status != 200:
                            logger.warning(
                                "Failed to download carousel item %d: HTTP %d", idx, resp.status
                            )
                            continue
                        data = await resp.read()
                except Exception as exc:
                    logger.warning("Error downloading carousel item %d: %s", idx, exc)
                    continue

                media_type = detect_media_type(entry)
                ext = extension_for_type(media_type, entry)
                duration = entry.get("duration")

                media_items.append(
                    MediaItem(
                        data=data,
                        media_type=media_type,
                        extension=ext,
                        index=idx,
                        duration=float(duration) if duration is not None else None,
                    )
                )
                logger.info("Downloaded carousel item %d/%d", idx + 1, len(entries))

        return media_items
