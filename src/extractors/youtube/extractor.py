"""Top-level YouTube extractor that delegates transcript work to a FallbackExtractorChain."""

import asyncio
import logging
import re
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import yt_dlp

from extractors.base import ContentExtractor, ExtractionResult
from extractors.chain import FallbackExtractorChain
from extractors.youtube.transcript_api_backend import TranscriptApiBackend
from extractors.youtube.yt_dlp_backend import YtDlpTranscriptBackend

logger = logging.getLogger(__name__)

_YOUTUBE_URL_PATTERNS = [
    r"(?:https?://)?(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)",
    r"(?:https?://)?(?:www\.)?youtube\.com/shorts/",
    r"(?:https?://)?(?:m\.)?youtube\.com/watch\?v=",
]

_DEFAULT_VIDEO_INFO: dict[str, Any] = {"title": "Unknown Title", "description": "", "duration": 0}


class YouTubeExtractor(ContentExtractor):
    """Extracts transcript and metadata from YouTube videos via a fallback chain."""

    def __init__(self) -> None:
        self._transcript_chain = FallbackExtractorChain(
            name="youtube-transcript-chain",
            extractors=[
                TranscriptApiBackend(),
                YtDlpTranscriptBackend(),
            ],
            timeout_seconds=120,
        )

    def get_name(self) -> str:
        return "youtube"

    def supports_url(self, url: str) -> bool:
        url = url.strip()
        return any(re.search(pattern, url, re.IGNORECASE) for pattern in _YOUTUBE_URL_PATTERNS)

    async def check_availability(self) -> bool:
        return await self._transcript_chain.check_availability()

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        video_id = self.extract_video_id(url)
        if not video_id:
            raise ValueError(f"Could not extract video ID from URL: {url}")

        logger.info("Processing YouTube video: %s", video_id)

        video_info = await self._get_video_info(url)
        title = video_info.get("title", "Unknown Title")
        duration = video_info.get("duration", 0)

        transcript_result = await self._transcript_chain.extract(url, video_id=video_id)
        transcript = transcript_result.text or ""

        text = f"Title: {title}\n\nTranscript: {transcript}"

        return ExtractionResult(
            text=text,
            media_items=[],
            metadata={
                "url": url,
                "video_id": video_id,
                "title": title,
                "duration": duration,
                "char_count": len(transcript),
            },
            source_url=url,
            source_type="youtube",
            extraction_method=f"youtube/{transcript_result.extraction_method}",
        )

    @staticmethod
    def extract_video_id(url: str) -> Optional[str]:
        """Extract YouTube video ID from various URL formats."""
        try:
            if "youtu.be/" in url:
                return url.split("youtu.be/")[-1].split("?")[0].split("&")[0]
            if "youtube.com/watch" in url:
                parsed = urlparse(url)
                return parse_qs(parsed.query).get("v", [None])[0]
            if "youtube.com/embed/" in url:
                return url.split("embed/")[-1].split("?")[0].split("&")[0]
            if "youtube.com/shorts/" in url:
                return url.split("shorts/")[-1].split("?")[0].split("&")[0]
            return None
        except Exception as exc:
            logger.error("Error extracting video ID from %s: %s", url, exc)
            return None

    @staticmethod
    async def _get_video_info(url: str) -> dict[str, Any]:
        """Retrieve basic video metadata via yt-dlp in a thread executor."""

        def _sync_extract() -> dict[str, Any]:
            try:
                ydl_opts = {
                    "extract_flat": False,
                    "ignoreerrors": True,
                    "no_warnings": True,
                    "quiet": True,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    if info:
                        return {
                            "title": info.get("title", "Unknown Title"),
                            "description": info.get("description", ""),
                            "duration": info.get("duration", 0),
                        }
            except Exception as exc:
                logger.warning("Could not extract video info: %s", exc)
            return dict(_DEFAULT_VIDEO_INFO)

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _sync_extract)
