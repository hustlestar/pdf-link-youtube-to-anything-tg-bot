"""PDF extraction from raw bytes (file uploads, not URLs)."""

import logging
from io import BytesIO
from typing import Any

import pypdf

from extractors.base import ContentExtractor, ExtractionResult

logger = logging.getLogger(__name__)


class PdfFileExtractor(ContentExtractor):
    """Extracts text from in-memory PDF bytes (e.g. Telegram file uploads).

    This extractor does NOT handle URLs — it provides an additional
    ``extract_from_bytes`` method for direct byte input.

    Adapted from the legacy ``PDFProcessor.extract_text_from_bytes`` path.
    """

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
        """Extract text from raw PDF *data*.

        Args:
            data: Raw PDF bytes.
            source_label: A human-readable label for the source (used in metadata).

        Returns:
            An :class:`ExtractionResult` with the extracted text.
        """
        reader = pypdf.PdfReader(BytesIO(data))
        text_parts: list[str] = []

        for page_num, page in enumerate(reader.pages):
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    text_parts.append(f"--- Page {page_num + 1} ---\n{page_text}")
            except Exception as exc:
                logger.warning("Error extracting text from page %d: %s", page_num + 1, exc)

        if not text_parts:
            raise RuntimeError("No text content extracted from PDF bytes")

        text = "\n\n".join(text_parts)
        return ExtractionResult(
            text=text,
            media_items=[],
            metadata={
                "source": source_label,
                "char_count": len(text),
                "page_count": len(reader.pages),
            },
            source_url=source_label,
            source_type="pdf",
            extraction_method=self.get_name(),
        )
