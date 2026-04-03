"""Transcript backend using the youtube-transcript-api library."""

import asyncio
import logging
from typing import Any

from youtube_transcript_api import YouTubeTranscriptApi

from extractors.base import ContentExtractor, ExtractionResult

logger = logging.getLogger(__name__)

PREFERRED_LANGUAGES = ["en", "en-US", "en-GB", "ru", "es"]


class TranscriptApiBackend(ContentExtractor):
    """Extracts YouTube transcripts via the youtube-transcript-api library (v1.x instance API).

    This is the fastest backend and should be tried first.
    """

    def __init__(self) -> None:
        self._api = YouTubeTranscriptApi()

    def get_name(self) -> str:
        return "youtube-transcript-api"

    def supports_url(self, url: str) -> bool:
        # Delegation-only backend; URL support is decided by the parent YouTubeExtractor.
        return True

    async def check_availability(self) -> bool:
        return True

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Extract transcript using youtube-transcript-api.

        Expects ``video_id`` in *kwargs*.
        """
        video_id: str = kwargs["video_id"]
        logger.info("[%s] Attempting extraction for video %s", self.get_name(), video_id)

        loop = asyncio.get_running_loop()
        transcript_text = await loop.run_in_executor(None, self._fetch_transcript, video_id)
        if not transcript_text or len(transcript_text.strip()) <= 50:
            raise RuntimeError(f"No usable transcript returned for {video_id}")

        return ExtractionResult(
            text=transcript_text,
            media_items=[],
            metadata={"video_id": video_id, "char_count": len(transcript_text)},
            source_url=url,
            source_type="youtube",
            extraction_method=self.get_name(),
        )

    # ------------------------------------------------------------------
    # Private helpers — adapted from the legacy YouTubeTranscriptApiExtractor
    # ------------------------------------------------------------------

    def _fetch_transcript(self, video_id: str) -> str | None:
        """Try multiple transcript selection strategies in order."""
        try:
            transcript_list = self._api.list(video_id)
            logger.info(
                "[%s] Available transcripts: %s",
                self.get_name(),
                [t.language_code for t in transcript_list],
            )

            # 1. Manual transcripts (better quality)
            for transcript in transcript_list:
                if not transcript.is_generated:
                    text = self._try_fetch(transcript)
                    if text:
                        logger.info("[%s] Success with manual transcript: %s", self.get_name(), transcript.language_code)
                        return text

            # 2. Auto-generated in preferred languages
            for transcript in transcript_list:
                if transcript.is_generated and transcript.language_code in PREFERRED_LANGUAGES:
                    text = self._try_fetch(transcript)
                    if text:
                        logger.info("[%s] Success with auto-generated: %s", self.get_name(), transcript.language_code)
                        return text

            # 3. Any available transcript
            for transcript in transcript_list:
                text = self._try_fetch(transcript)
                if text:
                    logger.info("[%s] Success with any transcript: %s", self.get_name(), transcript.language_code)
                    return text

        except Exception as list_error:
            logger.debug("Could not list transcripts: %s", list_error)
            # Fallback: direct fetch with preferred languages
            try:
                fetched = self._api.fetch(video_id, languages=PREFERRED_LANGUAGES)
                text = " ".join(snippet.text for snippet in fetched)
                if text.strip():
                    logger.info("[%s] Success with direct fetch", self.get_name())
                    return text.strip()
            except Exception:
                pass

        logger.warning("[%s] Failed to extract transcript", self.get_name())
        return None

    @staticmethod
    def _try_fetch(transcript: Any) -> str | None:
        """Attempt to fetch and join a single transcript object."""
        try:
            fetched = transcript.fetch()
            text = " ".join(snippet.text for snippet in fetched)
            return text.strip() if text.strip() else None
        except Exception:
            return None
