"""Shared media utilities for content extraction backends."""

import logging
import os
import tempfile
from typing import Any, Optional, Union

import aiofiles
import aiohttp

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {"jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff"}
)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def detect_media_type(info_or_filename: Union[dict[str, Any], str]) -> str:
    """Determine whether media is an image or video from a yt-dlp info dict or filename."""
    if isinstance(info_or_filename, dict):
        ext = info_or_filename.get("ext", "").lower()
        if ext in IMAGE_EXTENSIONS:
            return "image"
        if info_or_filename.get("vcodec") == "none" and ext not in {"mp4", "webm", "mov", "mkv"}:
            return "image"
        return "video"
    ext = str(info_or_filename).rsplit(".", 1)[-1].lower() if "." in str(info_or_filename) else ""
    return "image" if ext in IMAGE_EXTENSIONS else "video"


def extension_for_type(media_type: str, info: Optional[dict[str, Any]] = None) -> str:
    """Pick a file extension, preferring the yt-dlp info dict's ext field."""
    if info is not None:
        ext = info.get("ext", "")
        if ext:
            return ext
    if media_type == "video":
        return "mp4"
    if media_type == "audio":
        return "mp3"
    return "jpg"


async def stream_download(
    url: str,
    headers: Optional[dict[str, str]] = None,
    cookies: Optional[dict[str, str]] = None,
    timeout: float = 120,
) -> Optional[bytes]:
    """Stream-download a URL to a temp file and return the bytes, or None on failure."""
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="media_dl_")
        os.close(fd)

        client_timeout = aiohttp.ClientTimeout(total=timeout)
        async with aiohttp.ClientSession(timeout=client_timeout, cookies=cookies) as session:
            async with session.get(url, headers=headers or {}) as response:
                if response.status != 200:
                    logger.warning(
                        "Media download returned HTTP %d for %s", response.status, url
                    )
                    return None

                async with aiofiles.open(tmp_path, "wb") as f:
                    async for chunk in response.content.iter_chunked(64 * 1024):
                        await f.write(chunk)

        async with aiofiles.open(tmp_path, "rb") as f:
            return await f.read()
    except Exception as exc:
        logger.error("Failed to download media from %s: %s", url, exc)
        return None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
