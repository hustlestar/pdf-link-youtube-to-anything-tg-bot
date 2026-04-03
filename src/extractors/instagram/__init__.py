"""Instagram content extraction via fallback chain of backends."""

from extractors.instagram.browser_backend import BrowserBackend
from extractors.instagram.extractor import InstagramExtractor
from extractors.instagram.instaloader_backend import InstaloaderBackend
from extractors.instagram.yt_dlp_backend import YtDlpInstagramBackend

__all__ = [
    "BrowserBackend",
    "InstagramExtractor",
    "InstaloaderBackend",
    "YtDlpInstagramBackend",
]
