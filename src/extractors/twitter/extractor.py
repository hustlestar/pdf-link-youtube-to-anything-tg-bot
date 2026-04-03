"""Top-level Twitter/X extractor that delegates to a fallback chain of backends.

Chain order: YtDlpTwitterBackend -> FxTwitterApiBackend
yt-dlp is tried first because it handles video tweets well.
fxtwitter is the fallback for photo-only tweets and when yt-dlp is unavailable.
"""

import logging
import re
from typing import Any

from extractors.base import ContentExtractor, ExtractionResult
from extractors.chain import FallbackExtractorChain
from extractors.twitter.fxtwitter_backend import FxTwitterApiBackend
from extractors.twitter.yt_dlp_backend import YtDlpTwitterBackend

logger = logging.getLogger(__name__)

_TWITTER_STATUS_PATTERN = re.compile(
    r"https?://(?:www\.)?(?:twitter\.com|x\.com)/(\w+)/status/(\d+)"
)


def _normalize_twitter_url(url: str) -> str:
    """Normalize x.com URLs to twitter.com for consistency."""
    return re.sub(r"https?://(?:www\.)?x\.com/", "https://twitter.com/", url)


def _parse_tweet_url(url: str) -> tuple[str, str] | None:
    """Extract (username, tweet_id) from a Twitter/X status URL."""
    match = _TWITTER_STATUS_PATTERN.search(url)
    if match:
        return match.group(1), match.group(2)
    return None


class TwitterExtractor(ContentExtractor):
    """Extracts content from Twitter/X status URLs.

    Composes a FallbackExtractorChain of:
      1. YtDlpTwitterBackend  -- best for video tweets
      2. FxTwitterApiBackend  -- handles photos and serves as reliable fallback
    """

    def __init__(self, timeout_seconds: float = 120) -> None:
        self._chain = FallbackExtractorChain(
            name="twitter-chain",
            extractors=[
                YtDlpTwitterBackend(),
                FxTwitterApiBackend(),
            ],
            timeout_seconds=timeout_seconds,
        )

    def get_name(self) -> str:
        return "twitter"

    def supports_url(self, url: str) -> bool:
        return _TWITTER_STATUS_PATTERN.search(url) is not None

    async def check_availability(self) -> bool:
        return await self._chain.check_availability()

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        normalized_url = _normalize_twitter_url(url)
        parsed = _parse_tweet_url(normalized_url)

        if parsed is None:
            raise ValueError(f"Not a valid Twitter/X status URL: {url}")

        username, tweet_id = parsed
        logger.info(
            "Starting Twitter extraction for tweet %s by @%s", tweet_id, username
        )

        result = await self._chain.extract(normalized_url, **kwargs)

        # Ensure metadata always has parsed URL components regardless of backend
        result.metadata.setdefault("url", normalized_url)
        result.metadata.setdefault("author", username)
        result.metadata.setdefault("tweet_id", tweet_id)

        return result
