"""Transcript backend using yt-dlp subtitle download."""

import asyncio
import logging
import re
import tempfile
from pathlib import Path
from typing import Any

import yt_dlp

from extractors.base import ContentExtractor, ExtractionResult

logger = logging.getLogger(__name__)


class YtDlpTranscriptBackend(ContentExtractor):
    """Downloads subtitles via yt-dlp and extracts transcript text.

    This is the last-resort backend — it writes files to a temp directory.
    """

    def get_name(self) -> str:
        return "yt-dlp-subtitles"

    def supports_url(self, url: str) -> bool:
        # Delegation-only backend; URL support is decided by the parent YouTubeExtractor.
        return True

    async def check_availability(self) -> bool:
        return True

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
        """Extract transcript by downloading subtitles with yt-dlp.

        Expects ``video_id`` in *kwargs*.
        """
        video_id: str = kwargs["video_id"]
        logger.info("[%s] Attempting extraction for %s", self.get_name(), url)

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            ydl_opts = {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": ["en", "en-US", "en-GB", "ru", "es"],
                "skip_download": True,
                "outtmpl": str(temp_path / "%(title)s.%(ext)s"),
                "ignoreerrors": True,
                "no_warnings": True,
                "quiet": True,
                "no_check_certificate": True,
                "user_agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "referer": "https://www.youtube.com/",
                "extract_flat": False,
            }

            def _sync_download() -> None:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, _sync_download)

            subtitle_files = list(temp_path.glob("*.vtt")) + list(temp_path.glob("*.srt"))
            if not subtitle_files:
                raise RuntimeError("No subtitle files produced by yt-dlp")

            subtitle_file = subtitle_files[0]
            with open(subtitle_file, "r", encoding="utf-8") as fh:
                content = fh.read()

            cleaned = self._clean_vtt_content(content)
            if not cleaned or len(cleaned.strip()) <= 50:
                raise RuntimeError("Subtitle file contained no usable text")

            logger.info("[%s] Success with file: %s", self.get_name(), subtitle_file.name)

        return ExtractionResult(
            text=cleaned,
            media_items=[],
            metadata={"video_id": video_id, "char_count": len(cleaned)},
            source_url=url,
            source_type="youtube",
            extraction_method=self.get_name(),
        )

    # ------------------------------------------------------------------
    # Subtitle cleaning — ported from the legacy YtDlpExtractor
    # ------------------------------------------------------------------

    @staticmethod
    def _clean_vtt_content(content: str) -> str:
        """Strip VTT/SRT headers, timestamps, and duplicate lines."""
        lines = content.split("\n")
        text_lines: list[str] = []

        for line in lines:
            line = line.strip()
            if (
                not line
                or line.startswith("WEBVTT")
                or "-->" in line
                or line.isdigit()
                or re.match(r"^\d{2}:\d{2}:\d{2}", line)
            ):
                continue

            line = re.sub(r"<[^>]+>", "", line)
            line = re.sub(r"\d{2}:\d{2}:\d{2},\d{3}", "", line)

            if line and line not in text_lines:
                text_lines.append(line)

        return " ".join(text_lines)
