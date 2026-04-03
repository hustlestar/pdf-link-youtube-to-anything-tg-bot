"""Instagram extraction backend using the instaloader library.

Adapted from reel-post-saver's InstaloaderDownloader.  Media is
downloaded via aiohttp (not instaloader's built-in downloader) so we
can stream large files to temp files and stay async.
"""

import asyncio
import logging
import time
from typing import Any, Optional

from extractors.base import ContentExtractor, ExtractionResult, MediaItem
from extractors.media_utils import DEFAULT_USER_AGENT, stream_download
from infrastructure.cookie_converter import playwright_to_dict
from infrastructure.storage_state import StorageStateManager

logger = logging.getLogger(__name__)

# Conditional import -- the library is optional.
try:
    import instaloader as _instaloader_mod

    _INSTALOADER_AVAILABLE = True
except ImportError:
    _instaloader_mod = None  # type: ignore[assignment]
    _INSTALOADER_AVAILABLE = False


class InstaloaderBackend(ContentExtractor):
    """Extract Instagram content using the *instaloader* library.

    Instaloader provides reliable metadata extraction (caption, author,
    sidecar nodes) and works well for public posts.  It is tried as the
    second backend in the chain after yt-dlp.

    Args:
        storage_state_manager: Optional cookie manager.  When provided,
            Playwright cookies are injected into Instaloader's internal
            ``requests.Session``.
    """

    def __init__(self, storage_state_manager: Optional[StorageStateManager] = None) -> None:
        self._storage_state_manager = storage_state_manager

    def get_name(self) -> str:
        return "instaloader"

    def supports_url(self, url: str) -> bool:
        return True

    async def check_availability(self) -> bool:
        return _INSTALOADER_AVAILABLE

    # ------------------------------------------------------------------
    # Core extraction
    # ------------------------------------------------------------------

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        if not _INSTALOADER_AVAILABLE:
            raise RuntimeError("instaloader library is not installed")

        shortcode: Optional[str] = kwargs.get("shortcode")
        if not shortcode:
            raise ValueError("Cannot extract Instagram content without a shortcode")

        start = time.monotonic()
        logger.info("[%s] Starting extraction for shortcode=%s", self.get_name(), shortcode)

        loader, cookie_dict = await self._build_loader()

        loop = asyncio.get_running_loop()
        post = await loop.run_in_executor(
            None,
            lambda: _instaloader_mod.Post.from_shortcode(loader.context, shortcode),
        )

        caption = post.caption or ""
        author = post.owner_username or ""
        is_carousel = post.mediacount > 1

        if is_carousel:
            media_items = await self._download_carousel(post, loader, cookie_dict)
        else:
            media_items = await self._download_single(post, loader, cookie_dict)

        elapsed = time.monotonic() - start
        logger.info(
            "[%s] Extraction complete in %.2fs: %d media items, caption=%d chars",
            self.get_name(),
            elapsed,
            len(media_items),
            len(caption),
        )

        return ExtractionResult(
            text=caption or None,
            media_items=media_items,
            metadata={
                "url": url,
                "author": author,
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

    # ------------------------------------------------------------------
    # Loader construction
    # ------------------------------------------------------------------

    async def _build_loader(self) -> tuple[Any, dict[str, str]]:
        """Create an Instaloader instance and inject cookies if available.

        Returns:
            A tuple of ``(instaloader.Instaloader, cookie_dict)``.  The
            cookie dict is also returned so the aiohttp download session
            can reuse the same credentials.
        """
        loader = _instaloader_mod.Instaloader(
            quiet=True,
            user_agent=DEFAULT_USER_AGENT,
        )

        cookie_dict: dict[str, str] = {}

        if self._storage_state_manager is not None:
            state = await self._storage_state_manager.get_next_state()
            if state is not None:
                cookies = state.get("data", {}).get("cookies", [])
                if cookies:
                    cookie_dict = playwright_to_dict(cookies)
                    self._inject_cookies(loader, cookies)
                    logger.info(
                        "[%s] Injected %d cookies from storage state id=%s",
                        self.get_name(),
                        len(cookies),
                        state.get("id"),
                    )

        return loader, cookie_dict

    @staticmethod
    def _inject_cookies(loader: Any, cookies: list[dict[str, Any]]) -> None:
        """Inject Playwright cookies into Instaloader's requests session."""
        if loader and loader.context and hasattr(loader.context, "_session"):
            for cookie in cookies:
                name = cookie.get("name")
                value = cookie.get("value")
                if name and value:
                    loader.context._session.cookies.set(
                        name,
                        value,
                        domain=cookie.get("domain", ".instagram.com"),
                    )

    # ------------------------------------------------------------------
    # Media download
    # ------------------------------------------------------------------

    async def _download_single(
        self,
        post: Any,
        loader: Any,
        cookie_dict: dict[str, str],
    ) -> list[MediaItem]:
        """Download a single image or video from a post."""
        media_url = post.video_url if post.is_video else post.url
        media_type = "video" if post.is_video else "image"
        ext = "mp4" if post.is_video else "jpg"

        data = await stream_download(media_url, cookies=cookie_dict or None)
        if data is None:
            return []

        return [MediaItem(data=data, media_type=media_type, extension=ext, index=0)]

    async def _download_carousel(
        self,
        post: Any,
        loader: Any,
        cookie_dict: dict[str, str],
    ) -> list[MediaItem]:
        """Download all sidecar nodes from a carousel post."""
        logger.info("[%s] Downloading carousel with %d items", self.get_name(), post.mediacount)

        items: list[MediaItem] = []
        loop = asyncio.get_running_loop()
        sidecar_nodes = await loop.run_in_executor(None, lambda: list(post.get_sidecar_nodes()))

        for idx, node in enumerate(sidecar_nodes):
            media_url = node.video_url if node.is_video else node.display_url
            media_type = "video" if node.is_video else "image"
            ext = "mp4" if node.is_video else "jpg"

            data = await stream_download(media_url, cookies=cookie_dict or None)
            if data is not None:
                items.append(MediaItem(data=data, media_type=media_type, extension=ext, index=idx))
                logger.info(
                    "[%s] Downloaded carousel item %d/%d",
                    self.get_name(),
                    idx + 1,
                    post.mediacount,
                )

        if not items:
            raise RuntimeError("Failed to download any carousel items via instaloader")

        return items
