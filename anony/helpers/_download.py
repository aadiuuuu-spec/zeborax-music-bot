"""Safe download-cache validation and retention helpers."""

import mimetypes
import re
import time
from pathlib import Path


_EXTENSION = re.compile(r"^[a-zA-Z0-9]{1,10}$")
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def safe_file_extension(file_name: str | None, mime_type: str | None) -> str:
    """Return a short, path-safe extension for a Telegram media file."""
    suffix = Path(str(file_name or "")).suffix.lower().lstrip(".")
    if _EXTENSION.fullmatch(suffix):
        return suffix

    guessed = mimetypes.guess_extension(str(mime_type or "").split(";", 1)[0])
    extension = (guessed or "").lower().lstrip(".")
    return extension if _EXTENSION.fullmatch(extension) else "bin"


def download_rejection(
    duration: int, file_size: int, duration_limit: int, size_limit: int
) -> str | None:
    """Return the reason a download is rejected, or None when it is allowed."""
    if duration > duration_limit:
        return "duration"
    if file_size > size_limit:
        return "size"
    return None


def valid_video_id(value: str) -> bool:
    return bool(_VIDEO_ID.fullmatch(str(value or "")))


def cleanup_download_cache(directory: str, max_age_days: int = 7, now: float | None = None) -> int:
    """Remove stale download/cache fragments; call at startup before queues exist."""
    root = Path(directory)
    if not root.exists():
        return 0
    cutoff = (time.time() if now is None else now) - max(1, int(max_age_days)) * 86400
    removed = 0
    for path in root.iterdir():
        if not path.is_file():
            continue
        stale = path.name.endswith((".part", ".ytdl", ".temp"))
        try:
            stale = stale or path.stat().st_mtime < cutoff
            if stale:
                path.unlink(missing_ok=True)
                removed += 1
        except OSError:
            continue
    return removed
