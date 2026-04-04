"""PDF extraction from HTTP(S) URLs."""

import logging
from typing import Any
from urllib.parse import urlparse

import aiohttp

from extractors.base import ContentExtractor, ExtractionResult
from extractors.pdf._parsing import extract_text_from_bytes

logger = logging.getLogger(__name__)


class PdfUrlExtractor(ContentExtractor):
    """Downloads a PDF from a URL and extracts its text content."""

    def get_name(self) -> str:
        return "pdf-url"

    def supports_url(self, url: str) -> bool:
        url_lower = url.strip().lower()
        if not url_lower.startswith(("http://", "https://")):
            return False
        return urlparse(url_lower).path.endswith(".pdf")

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                response.raise_for_status()
                pdf_content = await response.read()

        text, page_count = await extract_text_from_bytes(pdf_content)

        if not text:
            raise RuntimeError(f"No text content extracted from PDF at {url}")

        return ExtractionResult(
            text=text,
            media_items=[],
            metadata={
                "url": url,
                "char_count": len(text),
                "page_count": page_count,
            },
            source_url=url,
            source_type="pdf",
            extraction_method=self.get_name(),
        )
