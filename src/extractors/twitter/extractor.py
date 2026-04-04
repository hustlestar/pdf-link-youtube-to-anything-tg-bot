"""Top-level Twitter/X extractor that delegates to a fallback chain of backends."""

import logging
from typing import Any

from extractors.base import ContentExtractor, ExtractionResult
from extractors.chain import FallbackExtractorChain
from extractors.twitter._utils import normalize_twitter_url, parse_tweet_url
from extractors.twitter.fxtwitter_backend import FxTwitterApiBackend
from extractors.twitter.yt_dlp_backend import YtDlpTwitterBackend

logger = logging.getLogger(__name__)


class TwitterExtractor(ContentExtractor):
    """Extracts content from Twitter/X status URLs via yt-dlp and fxtwitter API."""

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
        return parse_tweet_url(url) is not None

    async def check_availability(self) -> bool:
        return await self._chain.check_availability()

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        normalized_url = normalize_twitter_url(url)
        parsed = parse_tweet_url(normalized_url)

        if parsed is None:
            raise ValueError(f"Not a valid Twitter/X status URL: {url}")

        username, tweet_id = parsed
        logger.info(
            "Starting Twitter extraction for tweet %s by @%s", tweet_id, username
        )

        result = await self._chain.extract(normalized_url, **kwargs)

        result.metadata.setdefault("url", normalized_url)
        result.metadata.setdefault("author", username)
        result.metadata.setdefault("tweet_id", tweet_id)

        return result
