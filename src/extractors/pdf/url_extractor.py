"""PDF extraction from HTTP(S) URLs."""

import logging
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

import aiofiles
import aiohttp
import pypdf

from extractors.base import ContentExtractor, ExtractionResult

logger = logging.getLogger(__name__)


class PdfUrlExtractor(ContentExtractor):
    """Downloads a PDF from a URL and extracts its text content.

    Adapted from the legacy ``PDFProcessor.extract_text_from_url`` path.
    """

    def get_name(self) -> str:
        return "pdf-url"

    def supports_url(self, url: str) -> bool:
        """Check for .pdf extension in the URL path."""
        from urllib.parse import urlparse

        url_lower = url.strip().lower()
        if not url_lower.startswith(("http://", "https://")):
            return False
        path = urlparse(url_lower).path
        return path.endswith(".pdf")

    async def check_availability(self) -> bool:
        return True

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Download the PDF from *url* and return its extracted text."""
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                response.raise_for_status()
                pdf_content = await response.read()

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
            tmp_file.write(pdf_content)
            tmp_path = Path(tmp_file.name)

        try:
            text = await self._extract_text_from_path(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

        if not text:
            raise RuntimeError(f"No text content extracted from PDF at {url}")

        page_count = self._count_pages(pdf_content)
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

    # ------------------------------------------------------------------
    # Private helpers — ported from legacy PDFProcessor
    # ------------------------------------------------------------------

    @staticmethod
    async def _extract_text_from_path(pdf_path: Path) -> str | None:
        """Read a PDF from disk and return concatenated page text."""
        async with aiofiles.open(pdf_path, "rb") as fh:
            pdf_content = await fh.read()

        reader = pypdf.PdfReader(BytesIO(pdf_content))
        text_parts: list[str] = []

        for page_num, page in enumerate(reader.pages):
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    text_parts.append(f"--- Page {page_num + 1} ---\n{page_text}")
            except Exception as exc:
                logger.warning("Error extracting text from page %d: %s", page_num + 1, exc)

        return "\n\n".join(text_parts) if text_parts else None

    @staticmethod
    def _count_pages(pdf_bytes: bytes) -> int:
        """Return the number of pages in a PDF byte stream."""
        try:
            reader = pypdf.PdfReader(BytesIO(pdf_bytes))
            return len(reader.pages)
        except Exception:
            return 0
