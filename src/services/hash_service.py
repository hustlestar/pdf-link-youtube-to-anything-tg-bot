"""Content hash calculation and normalization service."""

import hashlib
import logging
import re
from typing import BinaryIO, Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

logger = logging.getLogger(__name__)

# Instagram shortcode extraction: matches /p/, /reel/, /reels/ paths
_INSTAGRAM_SHORTCODE_RE = re.compile(r"/(p|reel|reels)/([a-zA-Z0-9_-]+)")
_INSTAGRAM_HOSTS = {'instagram.com', 'www.instagram.com'}
_INSTAGR_AM_HOSTS = {'instagr.am', 'www.instagr.am'}

# Twitter/X status extraction
_TWITTER_STATUS_RE = re.compile(r"/(\w+)/status/(\d+)")
_TWITTER_HOSTS = {'twitter.com', 'www.twitter.com', 'x.com', 'www.x.com'}


class HashService:
    """Service for calculating content hashes for deduplication."""

    @staticmethod
    def _normalize_instagram_url(parsed_netloc: str, parsed_path: str) -> Optional[str]:
        """Normalize an Instagram URL to a canonical form.

        Extracts the shortcode and content type, producing a canonical URL:
            - /p/{shortcode} -> https://instagram.com/p/{shortcode}
            - /reel/{shortcode} -> https://instagram.com/reel/{shortcode}
            - /reels/{shortcode} -> https://instagram.com/reel/{shortcode}
            - instagr.am/{shortcode} -> https://instagram.com/p/{shortcode}

        Returns:
            Normalized URL string, or None if the URL is not a recognized Instagram content URL.
        """
        netloc = parsed_netloc.lower()

        # Handle instagr.am short links
        if netloc in _INSTAGR_AM_HOSTS:
            shortcode = parsed_path.strip('/').split('/')[0] if parsed_path.strip('/') else None
            if shortcode:
                return f"https://instagram.com/p/{shortcode}"
            return None

        # Handle instagram.com content URLs
        if netloc in _INSTAGRAM_HOSTS:
            match = _INSTAGRAM_SHORTCODE_RE.search(parsed_path)
            if match:
                content_type = match.group(1)
                shortcode = match.group(2)
                # Normalize /reels/ to /reel/
                if content_type == 'reels':
                    content_type = 'reel'
                return f"https://instagram.com/{content_type}/{shortcode}"

        return None

    @staticmethod
    def _normalize_twitter_url(parsed_netloc: str, parsed_path: str) -> Optional[str]:
        """Normalize a Twitter/X URL to a canonical form.

        Extracts the username and tweet ID, producing:
            https://twitter.com/{username}/status/{tweet_id}

        Handles both twitter.com and x.com domains.

        Returns:
            Normalized URL string, or None if the URL is not a recognized tweet URL.
        """
        netloc = parsed_netloc.lower()

        if netloc in _TWITTER_HOSTS:
            match = _TWITTER_STATUS_RE.search(parsed_path)
            if match:
                username = match.group(1)
                tweet_id = match.group(2)
                return f"https://twitter.com/{username}/status/{tweet_id}"

        return None

    @staticmethod
    def hash_url(url: str) -> str:
        """Normalize URL and calculate SHA256 hash.

        Normalization rules by platform:
        - YouTube: preserve video ID query param (v=...), strip everything else
        - Instagram: normalize to https://instagram.com/{type}/{shortcode}
        - Twitter/X: normalize to https://twitter.com/{user}/status/{id}
        - All others: strip query params and fragments

        Args:
            url: URL to hash

        Returns:
            SHA256 hex digest of normalized URL
        """
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        if netloc.startswith('www.'):
            netloc = netloc[4:]
        path = parsed.path.rstrip('/') or '/'

        # --- Instagram normalization ---
        instagram_normalized = HashService._normalize_instagram_url(netloc, path)
        if instagram_normalized is not None:
            hash_obj = hashlib.sha256(instagram_normalized.encode('utf-8'))
            return hash_obj.hexdigest()

        # --- Twitter/X normalization ---
        twitter_normalized = HashService._normalize_twitter_url(netloc, path)
        if twitter_normalized is not None:
            hash_obj = hashlib.sha256(twitter_normalized.encode('utf-8'))
            return hash_obj.hexdigest()

        # --- YouTube normalization ---
        preserved_query = ''
        youtube_hosts = {'www.youtube.com', 'youtube.com', 'm.youtube.com'}
        if netloc in youtube_hosts and path == '/watch':
            params = parse_qs(parsed.query)
            if 'v' in params:
                preserved_query = urlencode({'v': params['v'][0]})

        # --- Default normalization: strip query and fragment ---
        normalized_url = urlunparse((
            parsed.scheme.lower(),
            netloc,
            path,
            '',
            preserved_query,
            ''
        ))

        hash_obj = hashlib.sha256(normalized_url.encode('utf-8'))
        return hash_obj.hexdigest()

    @staticmethod
    async def hash_file_content(file: BinaryIO) -> str:
        """Calculate SHA256 of file content using streaming.

        Args:
            file: Binary file object

        Returns:
            SHA256 hex digest of file content
        """
        hash_obj = hashlib.sha256()
        chunk_size = 8192  # 8KB chunks

        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            hash_obj.update(chunk)

        return hash_obj.hexdigest()

    @staticmethod
    def hash_text(text: str) -> str:
        """Calculate SHA256 of text content.

        Args:
            text: Text to hash

        Returns:
            SHA256 hex digest
        """
        hash_obj = hashlib.sha256(text.encode('utf-8'))
        return hash_obj.hexdigest()

    @staticmethod
    def hash_bytes(data: bytes) -> str:
        """Calculate SHA256 of byte data.

        Args:
            data: Bytes to hash

        Returns:
            SHA256 hex digest
        """
        hash_obj = hashlib.sha256(data)
        return hash_obj.hexdigest()