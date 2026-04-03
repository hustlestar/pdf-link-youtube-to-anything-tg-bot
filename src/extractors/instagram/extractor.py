"""Top-level Instagram extractor that delegates to a FallbackExtractorChain.

The chain tries backends in order: yt-dlp -> instaloader -> browser.
"""

import logging
import re
from typing import Any, Optional

from extractors.base import ContentExtractor, ExtractionResult
from extractors.chain import FallbackExtractorChain
from extractors.instagram.browser_backend import BrowserBackend
from extractors.instagram.instaloader_backend import InstaloaderBackend
from extractors.instagram.yt_dlp_backend import YtDlpInstagramBackend
from infrastructure.browser_pool import BrowserPool
from infrastructure.storage_state import StorageStateManager

logger = logging.getLogger(__name__)

_INSTAGRAM_URL_PATTERN = re.compile(
    r"https?://(www\.)?(instagram\.com/(p|reel|reels|stories)/[a-zA-Z0-9_-]+|instagr\.am/[a-zA-Z0-9_-]+)",
    re.IGNORECASE,
)

_SHORTCODE_PATTERN = re.compile(r"/(p|reel|reels)/([a-zA-Z0-9_-]+)")


def extract_shortcode(url: str) -> Optional[str]:
    """Extract the Instagram shortcode from a post/reel URL.

    Handles URLs like:
        https://www.instagram.com/p/ABC123/
        https://www.instagram.com/reel/ABC123/
        https://www.instagram.com/reels/ABC123/
        https://instagr.am/ABC123

    Returns:
        The shortcode string, or ``None`` if the URL is not recognised.
    """
    match = _SHORTCODE_PATTERN.search(url)
    if match:
        return match.group(2)

    # instagr.am short links: the path segment IS the shortcode
    clean = url.split("?")[0].split("#")[0].rstrip("/")
    if "instagr.am" in clean:
        parts = clean.split("/")
        if parts:
            candidate = parts[-1]
            if candidate and candidate != "instagr.am":
                return candidate

    return None


class InstagramExtractor(ContentExtractor):
    """Extracts content (caption + media) from Instagram posts and reels.

    Internally delegates to a :class:`FallbackExtractorChain` that tries
    three backends in order:

    1. **yt-dlp** -- fastest, works for public posts.
    2. **instaloader** -- library-based, good for metadata.
    3. **Playwright browser** -- last resort, handles login-walled content.

    Args:
        storage_state_manager: Optional manager for rotating Playwright
            storage states (cookies).  Passed to backends that support it.
        browser_pool: Optional :class:`BrowserPool` for the browser backend.
        chain_timeout: Per-backend timeout in seconds (default 120).
    """

    def __init__(
        self,
        storage_state_manager: Optional[StorageStateManager] = None,
        browser_pool: Optional[BrowserPool] = None,
        chain_timeout: float = 120,
    ) -> None:
        self._storage_state_manager = storage_state_manager
        self._browser_pool = browser_pool

        backends: list[ContentExtractor] = [
            YtDlpInstagramBackend(storage_state_manager=storage_state_manager),
            InstaloaderBackend(storage_state_manager=storage_state_manager),
            BrowserBackend(browser_pool=browser_pool),
        ]

        self._chain = FallbackExtractorChain(
            name="instagram",
            extractors=backends,
            timeout_seconds=chain_timeout,
        )

    def get_name(self) -> str:
        return "instagram"

    def supports_url(self, url: str) -> bool:
        return bool(_INSTAGRAM_URL_PATTERN.search(url))

    async def check_availability(self) -> bool:
        return await self._chain.check_availability()

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Extract content from an Instagram URL.

        The shortcode is extracted from the URL and forwarded to
        every backend via ``kwargs["shortcode"]``.
        """
        shortcode = extract_shortcode(url)
        logger.info("Instagram extraction starting for url=%s shortcode=%s", url, shortcode)
        kwargs["shortcode"] = shortcode
        return await self._chain.extract(url, **kwargs)
