"""Allow group admins to restrict music requests to admins and authorized users."""

from pyrogram import filters, types

from anony import app, db
from anony.helpers import buttons


@app.on_message(filters.command(["playmode"]) & filters.group & ~app.bl_users)
async def play_mode_command(_, message: types.Message):
    if not message.from_user:
        return
    admins = await db.get_admins(message.chat.id)
    if message.from_user.id not in admins and message.from_user.id not in app.sudoers:
        return await buttons.rich_reply(message, "Only group admins can change play mode.")

    current = await db.get_play_mode(message.chat.id)
    requested = message.command[1].lower() if len(message.command) > 1 else "toggle"
    if requested not in {"on", "off", "toggle", "status"}:
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> <code>/playmode on</code>, <code>/playmode off</code> "
            "or <code>/playmode status</code>",
            expandable=False,
        )

    if requested == "status":
        enabled = current
    else:
        enabled = (not current) if requested == "toggle" else requested == "on"
        if enabled != current:
            await db.set_play_mode(message.chat.id, remove=not enabled)

    state = "ON" if enabled else "OFF"
    description = (
        "Only group admins and authorized users can request tracks."
        if enabled
        else "Members can request tracks; force-play remains admin restricted."
    )
    await buttons.rich_reply(
        message,
        f"<b>Group play mode: {state}</b>\n{description}",
        expandable=False,
    )
