"""Shared PDF text extraction helpers.

Centralises the page-by-page text extraction logic that both
``PdfUrlExtractor`` and ``PdfFileExtractor`` need.  All heavy work is
offloaded to a thread-pool executor so the event loop is never blocked.
"""

import asyncio
import logging
from io import BytesIO

import pypdf

logger = logging.getLogger(__name__)


def _extract_text_sync(pdf_bytes: bytes) -> tuple[str | None, int]:
    """Parse PDF bytes synchronously and return ``(text, page_count)``.

    This function is CPU-bound and must be called from an executor.
    """
    reader = pypdf.PdfReader(BytesIO(pdf_bytes))
    text_parts: list[str] = []

    for page_num, page in enumerate(reader.pages):
        try:
            page_text = page.extract_text()
            if page_text and page_text.strip():
                text_parts.append(f"--- Page {page_num + 1} ---\n{page_text}")
        except Exception as exc:
            logger.warning("Error extracting text from page %d: %s", page_num + 1, exc)

    text = "\n\n".join(text_parts) if text_parts else None
    return text, len(reader.pages)


async def extract_text_from_bytes(pdf_bytes: bytes) -> tuple[str | None, int]:
    """Extract text from raw PDF bytes without blocking the event loop.

    Returns:
        A tuple of ``(extracted_text, page_count)``.  ``extracted_text``
        is ``None`` when no usable text could be extracted.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _extract_text_sync, pdf_bytes)
