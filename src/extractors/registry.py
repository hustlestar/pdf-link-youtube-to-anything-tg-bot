"""Registry that maps source types to content extractors.

Provides a central lookup for URL-based extraction and a factory function
``build_registry`` that wires up all available extractors from configuration.
"""

import logging
from typing import Optional

from config.settings import BotConfig
from extractors.base import ContentExtractor

logger = logging.getLogger(__name__)


class ExtractorRegistry:
    """Registry mapping source types to content extractors.

    Source type strings correspond to :class:`SourceType` enum values
    (e.g. ``"youtube"``, ``"pdf_url"``, ``"web"``, ``"instagram"``, ``"twitter"``).
    """

    def __init__(self) -> None:
        self._extractors: dict[str, ContentExtractor] = {}

    def register(self, source_type: str, extractor: ContentExtractor) -> None:
        """Register an extractor for a given source type.

        Args:
            source_type: Key that callers will use to look up the extractor.
            extractor: The extractor instance.
        """
        logger.info(
            "Registered extractor %s for source type '%s'",
            extractor.get_name(),
            source_type,
        )
        self._extractors[source_type] = extractor

    def get(self, source_type: str) -> Optional[ContentExtractor]:
        """Return the extractor registered for *source_type*, or ``None``."""
        return self._extractors.get(source_type)

    def detect_and_get(self, url: str) -> Optional[tuple[str, ContentExtractor]]:
        """Auto-detect source type from URL and return ``(source_type, extractor)``.

        Iterates registered extractors in insertion order and returns the
        first one whose ``supports_url`` returns ``True``.  Returns ``None``
        if no extractor matches.
        """
        for source_type, extractor in self._extractors.items():
            if extractor.supports_url(url):
                return source_type, extractor
        return None

    @property
    def registered_types(self) -> list[str]:
        """Return a list of all registered source type keys."""
        return list(self._extractors.keys())

    def __contains__(self, source_type: str) -> bool:
        return source_type in self._extractors

    def __len__(self) -> int:
        return len(self._extractors)


def build_registry(config: Optional[BotConfig] = None) -> ExtractorRegistry:
    """Build a fully populated :class:`ExtractorRegistry`.

    Always registers: ``youtube``, ``pdf_url``, ``web``.
    Conditionally registers ``instagram`` and ``twitter`` (currently always
    registered; browser backends inside them are optional and self-disable
    when infrastructure is unavailable).

    Args:
        config: Application configuration.  Currently unused but accepted
            for forward-compatibility (e.g. conditional browser pool wiring).

    Returns:
        A populated :class:`ExtractorRegistry`.
    """
    from extractors.instagram.extractor import InstagramExtractor
    from extractors.pdf.url_extractor import PdfUrlExtractor
    from extractors.twitter.extractor import TwitterExtractor
    from extractors.web.extractor import WebExtractor
    from extractors.youtube.extractor import YouTubeExtractor

    registry = ExtractorRegistry()

    # --- Core extractors (always present) ---
    registry.register("youtube", YouTubeExtractor())
    registry.register("pdf_url", PdfUrlExtractor())
    registry.register("web", WebExtractor())

    # --- Social media extractors ---
    # Instagram and Twitter are always registered.  Their internal
    # backends gracefully degrade when optional infrastructure (e.g.
    # BrowserPool) is not provided.
    registry.register("instagram", InstagramExtractor())
    registry.register("twitter", TwitterExtractor())

    logger.info(
        "Extractor registry built with %d source types: %s",
        len(registry),
        registry.registered_types,
    )
    return registry
