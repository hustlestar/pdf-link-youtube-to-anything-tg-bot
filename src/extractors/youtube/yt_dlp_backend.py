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

# Pre-compiled regexes for VTT/SRT cleaning (used in tight loop)
_TIMESTAMP_PREFIX_RE = re.compile(r"^\d{2}:\d{2}:\d{2}")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SRT_TIMESTAMP_RE = re.compile(r"\d{2}:\d{2}:\d{2},\d{3}")


class YtDlpTranscriptBackend(ContentExtractor):
    """Downloads subtitles via yt-dlp and extracts transcript text (last-resort backend)."""

    def get_name(self) -> str:
        return "yt-dlp-subtitles"

    def supports_url(self, url: str) -> bool:
        return True

    async def extract(self, url: str, **kwargs: Any) -> ExtractionResult:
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
                # Intentionally omitted: "no_check_certificate" -- keep TLS verification enabled.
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

    @staticmethod
    def _clean_vtt_content(content: str) -> str:
        """Strip VTT/SRT headers, timestamps, and duplicate lines."""
        lines = content.split("\n")
        text_lines: list[str] = []
        seen: set[str] = set()

        for line in lines:
            line = line.strip()
            if (
                not line
                or line.startswith("WEBVTT")
                or "-->" in line
                or line.isdigit()
                or _TIMESTAMP_PREFIX_RE.match(line)
            ):
                continue

            line = _HTML_TAG_RE.sub("", line)
            line = _SRT_TIMESTAMP_RE.sub("", line)

            if line and line not in seen:
                text_lines.append(line)
                seen.add(line)

        return " ".join(text_lines)
