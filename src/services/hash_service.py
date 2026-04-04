"""Content hash calculation and normalization service."""

import hashlib
import logging
import re
from typing import BinaryIO, Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

logger = logging.getLogger(__name__)

_INSTAGRAM_SHORTCODE_RE = re.compile(r"/(p|reel|reels)/([a-zA-Z0-9_-]+)")
_INSTAGRAM_HOSTS = frozenset({'instagram.com'})
_INSTAGR_AM_HOSTS = frozenset({'instagr.am'})

_TWITTER_STATUS_RE = re.compile(r"/(\w+)/status/(\d+)")
_TWITTER_HOSTS = frozenset({'twitter.com', 'x.com'})

_YOUTUBE_HOSTS = frozenset({'youtube.com', 'm.youtube.com'})


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


class HashService:
    """Service for calculating content hashes for deduplication."""

    @staticmethod
    def _normalize_instagram_url(netloc: str, path: str) -> Optional[str]:
        """Normalize an Instagram URL to a canonical form, or return None."""
        if netloc in _INSTAGR_AM_HOSTS:
            shortcode = path.strip('/').split('/')[0] if path.strip('/') else None
            if shortcode:
                return f"https://instagram.com/p/{shortcode}"
            return None

        if netloc in _INSTAGRAM_HOSTS:
            match = _INSTAGRAM_SHORTCODE_RE.search(path)
            if match:
                content_type = match.group(1)
                shortcode = match.group(2)
                if content_type == 'reels':
                    content_type = 'reel'
                return f"https://instagram.com/{content_type}/{shortcode}"

        return None

    @staticmethod
    def _normalize_twitter_url(netloc: str, path: str) -> Optional[str]:
        """Normalize a Twitter/X URL to a canonical form, or return None."""
        if netloc in _TWITTER_HOSTS:
            match = _TWITTER_STATUS_RE.search(path)
            if match:
                return f"https://twitter.com/{match.group(1)}/status/{match.group(2)}"
        return None

    @staticmethod
    def hash_url(url: str) -> str:
        """Normalize URL by platform and return SHA256 hex digest."""
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        if netloc.startswith('www.'):
            netloc = netloc[4:]
        path = parsed.path.rstrip('/') or '/'

        instagram_normalized = HashService._normalize_instagram_url(netloc, path)
        if instagram_normalized is not None:
            return _sha256(instagram_normalized)

        twitter_normalized = HashService._normalize_twitter_url(netloc, path)
        if twitter_normalized is not None:
            return _sha256(twitter_normalized)

        preserved_query = ''
        if netloc in _YOUTUBE_HOSTS and path == '/watch':
            params = parse_qs(parsed.query)
            if 'v' in params:
                preserved_query = urlencode({'v': params['v'][0]})

        normalized_url = urlunparse((
            parsed.scheme.lower(),
            netloc,
            path,
            '',
            preserved_query,
            ''
        ))

        return _sha256(normalized_url)

    @staticmethod
    async def hash_file_content(file: BinaryIO) -> str:
        """Calculate SHA256 of file content using 8KB streaming."""
        hash_obj = hashlib.sha256()
        while True:
            chunk = file.read(8192)
            if not chunk:
                break
            hash_obj.update(chunk)
        return hash_obj.hexdigest()

    @staticmethod
    def hash_text(text: str) -> str:
        """Calculate SHA256 hex digest of text."""
        return _sha256(text)

    @staticmethod
    def hash_bytes(data: bytes) -> str:
        """Calculate SHA256 hex digest of bytes."""
        return hashlib.sha256(data).hexdigest()
