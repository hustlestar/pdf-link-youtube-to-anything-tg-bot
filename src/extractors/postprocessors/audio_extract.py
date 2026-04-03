"""Post-processor that extracts audio tracks from video media items via ffmpeg."""

import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Optional

from extractors.base import ExtractionResult, MediaItem
from extractors.postprocessors.base import PostProcessor

logger = logging.getLogger(__name__)

_VIDEO_MEDIA_TYPE = "video"
_AUDIO_MEDIA_TYPE = "audio"
_DEFAULT_AUDIO_EXTENSION = "mp3"
_DEFAULT_AUDIO_CODEC = "libmp3lame"
_DEFAULT_AUDIO_BITRATE = "192k"


class AudioExtractProcessor(PostProcessor):
    """Extracts audio from video MediaItems using ffmpeg subprocess."""

    def __init__(
        self,
        audio_codec: str = _DEFAULT_AUDIO_CODEC,
        audio_bitrate: str = _DEFAULT_AUDIO_BITRATE,
        audio_extension: str = _DEFAULT_AUDIO_EXTENSION,
    ) -> None:
        self._audio_codec = audio_codec
        self._audio_bitrate = audio_bitrate
        self._audio_extension = audio_extension

    def can_process(self, result: ExtractionResult) -> bool:
        return any(
            item.media_type == _VIDEO_MEDIA_TYPE for item in result.media_items
        )

    async def process(self, result: ExtractionResult) -> ExtractionResult:
        new_items: list[MediaItem] = list(result.media_items)
        audio_index = max((item.index for item in result.media_items), default=-1) + 1

        for item in result.media_items:
            if item.media_type != _VIDEO_MEDIA_TYPE:
                continue

            audio_bytes = await self._extract_audio(item)
            if audio_bytes is None:
                continue

            new_items.append(MediaItem(
                data=audio_bytes,
                media_type=_AUDIO_MEDIA_TYPE,
                extension=self._audio_extension,
                index=audio_index,
                duration=item.duration,
            ))
            audio_index += 1

        return ExtractionResult(
            text=result.text,
            media_items=new_items,
            metadata=result.metadata,
            source_url=result.source_url,
            source_type=result.source_type,
            extraction_method=result.extraction_method,
            is_carousel=result.is_carousel,
        )

    async def _extract_audio(self, item: MediaItem) -> Optional[bytes]:
        """Run ffmpeg to extract audio from a video's raw bytes."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            input_path = tmp_path / f"input.{item.extension}"
            output_path = tmp_path / f"output.{self._audio_extension}"

            input_path.write_bytes(item.data)

            cmd = [
                "ffmpeg",
                "-i", str(input_path),
                "-vn",
                "-acodec", self._audio_codec,
                "-b:a", self._audio_bitrate,
                "-y",
                str(output_path),
            ]

            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                _, stderr = await proc.communicate()

                if proc.returncode != 0:
                    logger.warning(
                        "ffmpeg audio extraction failed (rc=%d): %s",
                        proc.returncode,
                        stderr.decode(errors="replace")[:500],
                    )
                    return None

                if not output_path.exists():
                    logger.warning("ffmpeg produced no output file")
                    return None

                return output_path.read_bytes()

            except FileNotFoundError:
                logger.error("ffmpeg binary not found on PATH")
                return None
            except Exception:
                logger.exception("Unexpected error during audio extraction")
                return None
