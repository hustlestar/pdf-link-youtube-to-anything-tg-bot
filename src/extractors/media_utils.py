"""Shared media utilities for content extraction backends.

Consolidates duplicated media type detection, file extension mapping,
and stream-download logic that was previously copy-pasted across
Instagram and Twitter extraction backends.
"""

import logging
import os
import tempfile
from typing import Any, Optional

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


def detect_media_type(info_or_filename) -> str:
    """Determine whether media is an image or video.

    Accepts either a yt-dlp info dict or a filename/extension string.
    """
    if isinstance(info_or_filename, dict):
        ext = info_or_filename.get("ext", "").lower()
        if ext in IMAGE_EXTENSIONS:
            return "image"
        if info_or_filename.get("vcodec") == "none" and ext not in {"mp4", "webm", "mov", "mkv"}:
            return "image"
        return "video"
    # String: treat as filename
    ext = str(info_or_filename).rsplit(".", 1)[-1].lower() if "." in str(info_or_filename) else ""
    return "image" if ext in IMAGE_EXTENSIONS else "video"


def extension_for_type(media_type: str, info: Optional[dict[str, Any]] = None) -> str:
    """Pick a file extension for a media type.

    Uses the ``ext`` field from a yt-dlp info dict when provided,
    otherwise returns a default based on media_type.
    """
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
    """Stream-download a URL to a temporary file and return the bytes.

    Large media files (50-100 MB) are streamed to disk in 64 KiB chunks
    to avoid holding the entire response in memory during download.  The
    temporary file is removed after reading.

    Args:
        url: The URL to download.
        headers: Optional HTTP headers to send with the request.
        cookies: Optional cookies to attach to the session.
        timeout: Total request timeout in seconds (default 120).

    Returns:
        The downloaded bytes, or ``None`` if the download failed.
    """
    fd = None
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="media_dl_")
        os.close(fd)
        fd = None

        client_timeout = aiohttp.ClientTimeout(total=timeout)
        async with aiohttp.ClientSession(timeout=client_timeout, cookies=cookies) as session:
            async with session.get(url, headers=headers or {}) as response:
                if response.status != 200:
                    logger.warning(
                        "Media download returned HTTP %d for %s", response.status, url
                    )
                    return None

                with open(tmp_path, "wb") as f:
                    async for chunk in response.content.iter_chunked(64 * 1024):
                        f.write(chunk)

        with open(tmp_path, "rb") as f:
            return f.read()
    except Exception as exc:
        logger.error("Failed to download media from %s: %s", url, exc)
        return None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
