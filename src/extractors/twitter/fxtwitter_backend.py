"""Twitter/X extraction backend using the free fxtwitter API.

Handles both photo and video tweets. Particularly useful for photo-only tweets
that yt-dlp struggles with. No special dependencies beyond aiohttp.
Adapted from reel-post-saver-tg-bot TwitterApiDownloader.
"""

import asyncio
import logging
import re
from typing import Any, Optional

import aiohttp

from extractors.base import ContentExtractor, ExtractionResult, MediaItem

logger = logging.getLogger(__name__)

_FXTWITTER_API = "https://api.fxtwitter.com"
_STATUS_PATTERN = re.compile(r"(?:twitter\.com|x\.com)/(\w+)/status/(\d+)")
_API_TIMEOUT = aiohttp.ClientTimeout(total=15)
_DOWNLOAD_TIMEOUT = aiohttp.ClientTimeout(total=30)


def _extension_from_url(url: str, default: str = "jpg") -> str:
    """Infer file extension from a media URL."""
    path = url.split("?")[0]
    if "." in path:
        ext = path.rsplit(".", 1)[-1].lower()
        if ext in {"jpg", "jpeg", "png", "webp", "gif", "mp4", "mov", "webm"}:
            return ext
    return default


class FxTwitterApiBackend(ContentExtractor):
    """Extracts Twitter/X content via the public fxtwitter API."""

    def get_name(self) -> str:
        return "fxtwitter-api"

    def supports_url(self, url: str) -> bool:
        lower = url.lower()
        return ("twitter.com/" in lower or "x.com/" in lower) and "/status/" in lower

    async def check_availability(self) -> bool:
        # No special deps -- just HTTP. Always available.
        return True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_status_url(url: str) -> Optional[tuple[str, str]]:
        """Extract (username, tweet_id) from a Twitter/X status URL."""
        match = _STATUS_PATTERN.search(url)
        if not match:
            return None
        return match.group(1), match.group(2)

    async def _fetch_tweet(self, url: str) -> Optional[dict[str, Any]]:
        """Call fxtwitter API and return the tweet dict."""
        parsed = self._parse_status_url(url)
        if parsed is None:
            return None

        username, tweet_id = parsed
        api_url = f"{_FXTWITTER_API}/{username}/status/{tweet_id}"

        try:
            async with aiohttp.ClientSession(timeout=_API_TIMEOUT) as session:
                async with session.get(api_url) as resp:
                    if resp.status != 200:
                        logger.warning(
                            "fxtwitter API returned HTTP %d for %s", resp.status, api_url
                        )
                        return None
                    data = await resp.json()
                    return data.get("tweet")
        except Exception as exc:
            logger.warning("Error fetching tweet from fxtwitter API: %s", exc)
            return None

    @staticmethod
    async def _download_url(url: str) -> Optional[bytes]:
        """Download bytes from a single URL."""
        try:
            async with aiohttp.ClientSession(timeout=_DOWNLOAD_TIMEOUT) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        return await resp.read()
                    logger.warning("Failed to download %s: HTTP %d", url, resp.status)
                    return None
        except Exception as exc:
            logger.warning("Error downloading %s: %s", url, exc)
            return None

    @staticmethod
    async def _download_batch(
        tasks: list[tuple[str, str, int]],
    ) -> list[tuple[bytes, str, int]]:
        """Download multiple URLs in parallel. Returns list of (data, media_type, index)."""

        async def _fetch(
            session: aiohttp.ClientSession, url: str, media_type: str, index: int
        ) -> Optional[tuple[bytes, str, int]]:
            try:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        return (content, media_type, index)
                    logger.warning("Failed to download %s: HTTP %d", url, resp.status)
            except Exception as exc:
                logger.warning("Error downloading %s: %s", url, exc)
            return None

        async with aiohttp.ClientSession(timeout=_DOWNLOAD_TIMEOUT) as session:
            results = await asyncio.gather(
                *[_fetch(session, url, mt, idx) for url, mt, idx in tasks]
            )

        return [r for r in results if r is not None]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        logger.info("Attempting Twitter extraction via fxtwitter API for %s", url)

        parsed = self._parse_status_url(url)
        if parsed is None:
            raise ValueError(f"Could not parse Twitter status URL: {url}")

        username, tweet_id = parsed

        tweet = await self._fetch_tweet(url)
        if tweet is None:
            raise RuntimeError(f"fxtwitter API failed to fetch tweet {tweet_id}")

        tweet_text = tweet.get("text", "")
        author = tweet.get("author", {})
        author_name = author.get("screen_name") or author.get("name") or username

        media = tweet.get("media")
        media_items = await self._build_media_items(media) if media else []
        is_carousel = len(media_items) > 1

        return ExtractionResult(
            text=tweet_text,
            media_items=media_items,
            metadata={
                "url": url,
                "author": author_name,
                "tweet_id": tweet_id,
                "has_media": len(media_items) > 0,
                "media_count": len(media_items),
            },
            source_url=url,
            source_type="twitter",
            extraction_method=self.get_name(),
            is_carousel=is_carousel,
        )

    async def _build_media_items(self, media: dict[str, Any]) -> list[MediaItem]:
        """Download all photos and videos from the fxtwitter media dict."""
        photos: list[dict[str, Any]] = media.get("photos") or []
        videos: list[dict[str, Any]] = media.get("videos") or []

        if not photos and not videos:
            return []

        # Build download task list: (url, media_type, index)
        download_tasks: list[tuple[str, str, int]] = []
        for idx, photo in enumerate(photos):
            photo_url = photo.get("url")
            if photo_url:
                download_tasks.append((photo_url, "image", idx))

        video_offset = len(photos)
        for idx, video in enumerate(videos):
            video_url = video.get("url")
            if video_url:
                download_tasks.append((video_url, "video", video_offset + idx))

        if not download_tasks:
            return []

        # Single item fast path
        if len(download_tasks) == 1:
            dl_url, mt, dl_idx = download_tasks[0]
            data = await self._download_url(dl_url)
            if data is None:
                return []
            ext = _extension_from_url(dl_url, "mp4" if mt == "video" else "jpg")
            return [MediaItem(data=data, media_type=mt, extension=ext, index=dl_idx)]

        # Parallel download for multi-media tweets
        results = await self._download_batch(download_tasks)

        # Build a reliable index -> URL mapping; idx is the *media* index,
        # not the position in download_tasks, so a direct list lookup is unsafe.
        url_by_index: dict[int, str] = {idx: dl_url for dl_url, _, idx in download_tasks}

        items: list[MediaItem] = []
        for data, mt, idx in results:
            orig_url = url_by_index.get(idx, "")
            ext = _extension_from_url(orig_url, "mp4" if mt == "video" else "jpg")
            items.append(MediaItem(data=data, media_type=mt, extension=ext, index=idx))

        # Sort by index for consistent ordering
        items.sort(key=lambda item: item.index)
        return items
