"""Core abstractions for the unified content extraction system."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class MediaItem:
    """A single media artifact extracted from a content source."""

    data: bytes
    media_type: str  # "video" | "image" | "audio"
    extension: str
    index: int = 0
    duration: Optional[float] = None


@dataclass
class ExtractionResult:
    """The unified output of any content extraction operation."""

    text: Optional[str]
    media_items: list[MediaItem]
    metadata: dict[str, Any]
    source_url: str
    source_type: str
    extraction_method: str
    is_carousel: bool = False


class ExtractionError(Exception):
    """Raised when all extraction attempts for a URL have failed."""

    def __init__(self, message: str, attempts: Optional[list[dict[str, Any]]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.attempts: list[dict[str, Any]] = attempts or []

    def add_attempt(self, extractor_name: str, error: str, duration: float) -> None:
        self.attempts.append({
            "extractor_name": extractor_name,
            "error": error,
            "duration": duration,
        })

    def __str__(self) -> str:
        parts = [self.message]
        for attempt in self.attempts:
            parts.append(
                f"  - {attempt['extractor_name']}: {attempt['error']} "
                f"({attempt['duration']:.2f}s)"
            )
        return "\n".join(parts)


class ContentExtractor(ABC):
    """Interface that every content source extractor must implement."""

    @abstractmethod
    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Extract content from the given URL."""
        ...

    @abstractmethod
    def get_name(self) -> str:
        """Return a human-readable identifier for this extractor."""
        ...

    @abstractmethod
    def supports_url(self, url: str) -> bool:
        """Return True if this extractor can handle the given URL."""
        ...

    async def check_availability(self) -> bool:
        """Return True if this extractor's external dependencies are available.

        Default implementation assumes the extractor is always available.
        Subclasses should override when they depend on optional services
        (e.g. Playwright browser pool, external APIs with health endpoints).
        """
        return True
