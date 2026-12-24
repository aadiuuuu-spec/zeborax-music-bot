"""Permission restoration helpers for scheduled group quiet hours."""


def permissions_to_restore(original: dict, current: dict) -> dict:
    """Restore only the permission changed by night mode.

    If an administrator has changed the locked permission while night mode is
    active, leave that newer setting untouched.
    """
    if not isinstance(original, dict) or not isinstance(current, dict):
        return {}
    if current.get("can_send_messages") is not False:
        return {}
    if "can_send_messages" not in original:
        return {}
    return {"can_send_messages": original["can_send_messages"]}
