from html import escape


def user_mention(user_or_id, display_name=None, link_only=False) -> str:
    """Build one safe Telegram user link or HTML mention with a real name or numeric ID."""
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
