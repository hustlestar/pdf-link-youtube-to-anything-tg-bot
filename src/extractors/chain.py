"""Fallback chain that tries multiple extractors in order until one succeeds."""

import asyncio
import logging
import time
from typing import Any

from extractors.base import ContentExtractor, ExtractionError, ExtractionResult

logger = logging.getLogger(__name__)


class FallbackExtractorChain(ContentExtractor):
    """Wraps an ordered list of extractors and tries each one until success."""

    def __init__(
        self,
        name: str,
        extractors: list[ContentExtractor],
        timeout_seconds: float = 120,
    ) -> None:
        self._name = name
        self._extractors = extractors
        self._timeout_seconds = timeout_seconds

    def get_name(self) -> str:
        return self._name

    def supports_url(self, url: str) -> bool:
        return any(ext.supports_url(url) for ext in self._extractors)

    async def check_availability(self) -> bool:
        for extractor in self._extractors:
            if await extractor.check_availability():
                return True
        return False

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        extraction_error = ExtractionError(
            f"All extractors in chain '{self._name}' failed for {url}"
        )

        for extractor in self._extractors:
            extractor_name = extractor.get_name()

            if not await extractor.check_availability():
                logger.info(
                    "Skipping unavailable extractor %s in chain %s",
                    extractor_name,
                    self._name,
                )
                extraction_error.add_attempt(
                    extractor_name=extractor_name,
                    error="unavailable",
                    duration=0.0,
                )
                continue

            start = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    extractor.extract(url, **kwargs),
                    timeout=self._timeout_seconds,
                )
                elapsed = time.monotonic() - start
                logger.info(
                    "Extractor %s succeeded in chain %s (%.2fs)",
                    extractor_name,
                    self._name,
                    elapsed,
                )
                return result

            except asyncio.TimeoutError:
                elapsed = time.monotonic() - start
                logger.warning(
                    "Extractor %s timed out after %.2fs in chain %s",
                    extractor_name,
                    elapsed,
                    self._name,
                )
                extraction_error.add_attempt(
                    extractor_name=extractor_name,
                    error=f"timeout after {elapsed:.2f}s",
                    duration=elapsed,
                )

            except Exception as exc:
                elapsed = time.monotonic() - start
                logger.warning(
                    "Extractor %s failed in chain %s (%.2fs): %s",
                    extractor_name,
                    self._name,
                    elapsed,
                    exc,
                )
                extraction_error.add_attempt(
                    extractor_name=extractor_name,
                    error=str(exc),
                    duration=elapsed,
                )

        raise extraction_error
