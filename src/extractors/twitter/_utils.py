"""Shared utilities for Twitter/X extraction backends."""

import re
from typing import Optional

_TWITTER_STATUS_PATTERN = re.compile(
    r"https?://(?:www\.)?(?:twitter\.com|x\.com)/(\w+)/status/(\d+)"
)


def normalize_twitter_url(url: str) -> str:
    """Normalize x.com URLs to twitter.com for consistency."""
    return re.sub(r"https?://(?:www\.)?x\.com/", "https://twitter.com/", url)


def parse_tweet_url(url: str) -> Optional[tuple[str, str]]:
    """Extract (username, tweet_id) from a Twitter/X status URL."""
    match = _TWITTER_STATUS_PATTERN.search(url)
    if match:
        return match.group(1), match.group(2)
    return None
