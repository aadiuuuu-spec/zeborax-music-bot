"""Pure helpers for validating Telegram media downloads."""

import mimetypes
import re
from pathlib import Path


_EXTENSION = re.compile(r"^[a-zA-Z0-9]{1,10}$")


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
