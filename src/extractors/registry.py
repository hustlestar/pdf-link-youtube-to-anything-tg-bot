"""Registry that maps source types to content extractors."""

import logging
from typing import Optional

from config.settings import BotConfig
from extractors.base import ContentExtractor

logger = logging.getLogger(__name__)


class ExtractorRegistry:
    """Registry mapping source types (e.g. "youtube", "instagram") to ContentExtractor instances."""

    def __init__(self) -> None:
        self._extractors: dict[str, ContentExtractor] = {}

    def register(self, source_type: str, extractor: ContentExtractor) -> None:
        logger.info(
            "Registered extractor %s for source type '%s'",
            extractor.get_name(),
            source_type,
        )
        self._extractors[source_type] = extractor

    def get(self, source_type: str) -> Optional[ContentExtractor]:
        return self._extractors.get(source_type)

    def detect_and_get(self, url: str) -> Optional[tuple[str, ContentExtractor]]:
        """Auto-detect source type from URL and return (source_type, extractor) or None."""
        for source_type, extractor in self._extractors.items():
            if extractor.supports_url(url):
                return source_type, extractor
        return None

    @property
    def registered_types(self) -> list[str]:
        return list(self._extractors.keys())

    def __contains__(self, source_type: str) -> bool:
        return source_type in self._extractors

    def __len__(self) -> int:
        return len(self._extractors)


def build_registry(config: Optional[BotConfig] = None) -> ExtractorRegistry:
    """Build a fully populated ExtractorRegistry with all available extractors."""
    from extractors.instagram.extractor import InstagramExtractor
    from extractors.pdf.url_extractor import PdfUrlExtractor
    from extractors.twitter.extractor import TwitterExtractor
    from extractors.web.extractor import WebExtractor
    from extractors.youtube.extractor import YouTubeExtractor

    registry = ExtractorRegistry()

    registry.register("youtube", YouTubeExtractor())
    registry.register("pdf_url", PdfUrlExtractor())
    registry.register("web", WebExtractor())
    registry.register("instagram", InstagramExtractor())
    registry.register("twitter", TwitterExtractor())

    logger.info(
        "Extractor registry built with %d source types: %s",
        len(registry),
        registry.registered_types,
    )
    return registry
