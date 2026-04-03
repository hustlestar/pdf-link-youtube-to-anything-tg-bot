"""Base interface for post-processing extraction results."""

from abc import ABC, abstractmethod

from extractors.base import ExtractionResult


class PostProcessor(ABC):
    """Interface for transformations applied to an ExtractionResult after extraction."""

    @abstractmethod
    async def process(self, result: ExtractionResult) -> ExtractionResult:
        """Apply this post-processing step and return a (possibly new) result."""
        ...

    @abstractmethod
    def can_process(self, result: ExtractionResult) -> bool:
        """Return True if this processor is applicable to the given result."""
        ...
