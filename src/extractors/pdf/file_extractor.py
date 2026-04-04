"""PDF extraction from raw bytes (file uploads, not URLs)."""

import logging
from typing import Any

from extractors.base import ContentExtractor, ExtractionResult
from extractors.pdf._parsing import extract_text_from_bytes

logger = logging.getLogger(__name__)


class PdfFileExtractor(ContentExtractor):
    """Extracts text from in-memory PDF bytes (e.g. Telegram file uploads)."""

    def get_name(self) -> str:
        return "pdf-file"

    def supports_url(self, url: str) -> bool:
        # This extractor handles file bytes, not URLs.
        return False

    async def check_availability(self) -> bool:
        return True

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Not applicable for file-based extraction.

        Callers should use :meth:`extract_from_bytes` instead.
        If invoked anyway (e.g. via a chain), it raises.
        """
        raise NotImplementedError(
            "PdfFileExtractor does not support URL-based extraction. "
            "Use extract_from_bytes() instead."
        )

    async def extract_from_bytes(self, data: bytes, source_label: str = "uploaded-file") -> ExtractionResult:
        """Extract text from raw PDF bytes."""
        text, page_count = await extract_text_from_bytes(data)

        if not text:
            raise RuntimeError("No text content extracted from PDF bytes")

        return ExtractionResult(
            text=text,
            media_items=[],
            metadata={
                "source": source_label,
                "char_count": len(text),
                "page_count": page_count,
            },
            source_url=source_label,
            source_type="pdf",
            extraction_method=self.get_name(),
        )
