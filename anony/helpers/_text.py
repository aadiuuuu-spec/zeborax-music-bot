# Shared text cleanup for Rich Message player and queue cards.

import re
from html import unescape


def clean_track_title(value, limit: int = 40) -> str:
    """Keep the first title segment and truncate without dangling open brackets."""
    title = str(value or "Unknown").split("|", 1)[0].strip() or "Unknown"
    if len(title) <= limit:
        return title
    shortened = title[:limit].rstrip().rstrip("([|").rstrip()
    if not shortened:
        shortened = title[:limit].rstrip()
    return shortened + "…"


def clean_requester(value) -> str:
    """Turn a Telegram mention or escaped mention into safe plain display text."""
    text = str(value or "")
    for _ in range(2):
        text = unescape(text)
        text = re.sub(r"<[^>]*>", "", text)
    return unescape(text).strip() or "Unknown"

