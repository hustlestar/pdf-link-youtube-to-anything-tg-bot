"""Web page content extractor using Crawl4AI.

Adapted from the legacy ``WebScraperProcessor``.
"""

import logging
import re
from typing import Any
from urllib.parse import urlparse

from crawl4ai import AsyncWebCrawler

from extractors.base import ContentExtractor, ExtractionResult

logger = logging.getLogger(__name__)

# Domains that have their own dedicated extractors and must NOT be handled as
# generic web pages.  Instagram and Twitter will be added once T6/T7 land; they
# are included here proactively so the web extractor never accidentally claims
# those URLs.
_EXCLUDED_DOMAINS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "instagram.com",
    "www.instagram.com",
    "instagr.am",
    "twitter.com",
    "www.twitter.com",
    "x.com",
    "www.x.com",
}

_YOUTUBE_PATTERNS = [
    r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)",
    r"youtube\.com/shorts/",
    r"m\.youtube\.com/watch\?v=",
]


class WebExtractor(ContentExtractor):
    """Extracts the main textual content from any HTTP(S) web page.

    Excludes URLs that belong to YouTube, PDF, Instagram, or Twitter sources
    so that the dedicated extractors handle them instead.
    """

    def get_name(self) -> str:
        return "web"

    def supports_url(self, url: str) -> bool:
        url = url.strip()
        if not url.startswith(("http://", "https://")):
            return False

        try:
            parsed = urlparse(url)
            if not parsed.netloc:
                return False
        except Exception:
            return False

        # Exclude PDF URLs
        url_lower = url.lower()
        if url_lower.endswith(".pdf") or "pdf" in url_lower:
            return False

        # Exclude YouTube URLs
        if any(re.search(pattern, url, re.IGNORECASE) for pattern in _YOUTUBE_PATTERNS):
            return False

        # Exclude social-media domains with dedicated extractors
        domain = parsed.netloc.lower()
        if domain in _EXCLUDED_DOMAINS:
            return False

        return True

    async def check_availability(self) -> bool:
        return True

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Crawl *url* and return the cleaned main content."""
        async with AsyncWebCrawler(verbose=True, headless=True) as crawler:
            # First attempt: target semantic content containers
            result = await crawler.arun(
                url=url,
                word_count_threshold=10,
                bypass_cache=True,
                css_selector="article, main, .content, .post, .entry, [role='main']",
                exclude_tags=["nav", "footer", "header", "aside", "script", "style"],
            )

            main_content = self._pick_content(result) if result.success else ""

            if not main_content or len(main_content.strip()) < 50:
                # Fallback: unrestricted crawl
                result = await crawler.arun(
                    url=url,
                    word_count_threshold=10,
                    bypass_cache=True,
                )
                if not result.success:
                    raise RuntimeError(f"Failed to crawl URL {url}: {result.error_message}")
                main_content = self._pick_content(result)

        if not main_content or len(main_content.strip()) < 50:
            raise RuntimeError(f"No meaningful content extracted from {url}")

        title = self._extract_title(result)
        description = (result.metadata.get("description", "") if result.metadata else "")
        cleaned = self._clean_content(main_content)

        return ExtractionResult(
            text=cleaned,
            media_items=[],
            metadata={
                "url": url,
                "title": title,
                "description": description,
                "domain": self._get_domain(url),
                "word_count": len(cleaned.split()),
                "char_count": len(cleaned),
            },
            source_url=url,
            source_type="web",
            extraction_method=self.get_name(),
        )

    # ------------------------------------------------------------------
    # Private helpers — ported from legacy WebScraperProcessor
    # ------------------------------------------------------------------

    @staticmethod
    def _pick_content(result: Any) -> str:
        """Select the best textual representation from a crawl result."""
        return result.cleaned_html or result.markdown or ""

    @staticmethod
    def _extract_title(result: Any) -> str:
        """Best-effort title extraction from metadata or HTML."""
        title = "Unknown Title"
        if result.metadata:
            title = result.metadata.get("title", title)
        if title == "Unknown Title" and result.cleaned_html:
            match = re.search(r"<h1[^>]*>(.*?)</h1>", result.cleaned_html, re.IGNORECASE | re.DOTALL)
            if match:
                title = match.group(1).strip()
        return title

    @staticmethod
    def _clean_content(content: str) -> str:
        """Normalize whitespace and strip HTML tags from extracted content."""
        if not content:
            return ""
        content = re.sub(r"\n\s*\n\s*\n+", "\n\n", content)
        content = re.sub(r" +", " ", content)
        content = re.sub(r"<[^>]+>", "", content)
        content = content.replace("\\n", "\n")
        content = content.replace("\\t", " ")
        return content.strip()

    @staticmethod
    def _get_domain(url: str) -> str:
        """Extract bare domain name from a URL."""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except Exception:
            return "unknown"
