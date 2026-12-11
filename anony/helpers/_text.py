# Shared text cleanup for Rich Message player and queue cards.

import re
from html import escape, unescape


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


def user_mention(user_or_id, display_name=None, link_only=False) -> str:
    """Build one safe Telegram HTML mention with a real name or numeric ID."""
    user_id = getattr(user_or_id, "id", user_or_id)
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        user_id = 0

    if display_name is None and not isinstance(user_or_id, (int, str)):
        first = getattr(user_or_id, "first_name", None) or getattr(user_or_id, "name", None)
        last = getattr(user_or_id, "last_name", None)
        display_name = " ".join(part for part in (first, last) if part).strip()

    name = str(display_name or user_id or "Unknown").strip() or str(user_id or "Unknown")
    url = f"tg://user?id={user_id}"
    return url if link_only else f'<a href="{url}">{escape(name)}</a>'
