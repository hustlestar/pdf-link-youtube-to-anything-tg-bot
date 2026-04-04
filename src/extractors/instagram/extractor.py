"""Top-level Instagram extractor that delegates to a FallbackExtractorChain."""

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
    """Extract the Instagram shortcode from a post/reel URL."""
    match = _SHORTCODE_PATTERN.search(url)
    if match:
        return match.group(2)

    clean = url.split("?")[0].split("#")[0].rstrip("/")
    if "instagr.am" in clean:
        parts = clean.split("/")
        if parts:
            candidate = parts[-1]
            if candidate and candidate != "instagr.am":
                return candidate

    return None


class InstagramExtractor(ContentExtractor):
    """Extracts caption + media from Instagram posts/reels via yt-dlp, instaloader, or browser."""

    def __init__(
        self,
        storage_state_manager: Optional[StorageStateManager] = None,
        browser_pool: Optional[BrowserPool] = None,
        chain_timeout: float = 120,
    ) -> None:
        self._chain = FallbackExtractorChain(
            name="instagram",
            extractors=[
                YtDlpInstagramBackend(storage_state_manager=storage_state_manager),
                InstaloaderBackend(storage_state_manager=storage_state_manager),
                BrowserBackend(browser_pool=browser_pool),
            ],
            timeout_seconds=chain_timeout,
        )

    def get_name(self) -> str:
        return "instagram"

    def supports_url(self, url: str) -> bool:
        return bool(_INSTAGRAM_URL_PATTERN.search(url))

    async def check_availability(self) -> bool:
        return await self._chain.check_availability()

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        shortcode = extract_shortcode(url)
        logger.info("Instagram extraction starting for url=%s shortcode=%s", url, shortcode)
        kwargs["shortcode"] = shortcode
        return await self._chain.extract(url, **kwargs)
