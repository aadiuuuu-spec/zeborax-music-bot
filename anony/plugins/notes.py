"""Persistent per-group notes, stored in MongoDB."""

import html
import re

from pyrogram import filters, types

from anony import app, db
from anony.helpers import buttons


_NOTE_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,40}$")


async def _is_group_admin(message: types.Message) -> bool:
    if not message.from_user:
        return False
    if message.from_user.id in app.sudoers:
        return True
    return message.from_user.id in await db.get_admins(message.chat.id)


@app.on_message(filters.command(["save"]) & filters.group & ~app.bl_users)
async def save_note(_, message: types.Message):
    if not await _is_group_admin(message):
        return await buttons.rich_reply(message, "Only group admins can save or change notes.")
    if len(message.command) < 2:
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> <code>/save note_name note content</code>\n"
            "Or reply to a text message with <code>/save note_name</code>.",
            expandable=False,
        )

    name = message.command[1].lower()
    if not _NOTE_NAME.fullmatch(name):
        return await buttons.rich_reply(
            message, "Note names can contain letters, numbers, _ and - (up to 40 characters)."
        )

    content = ""
    if message.reply_to_message:
        content = message.reply_to_message.text or message.reply_to_message.caption or ""
    if not content and len(message.command) >= 3:
        content = message.text.split(None, 2)[2].strip()
    if not content:
        return await buttons.rich_reply(message, "There is no text to save. Reply to a text message or provide note content.")
    if len(content) > 3500:
        return await buttons.rich_reply(message, "Notes are limited to 3,500 characters.")

    await db.save_note(message.chat.id, name, content)
    await buttons.rich_reply(
        message, f"Saved note <code>#{html.escape(name)}</code> in this group."
    )


@app.on_message(filters.command(["get"]) & filters.group & ~app.bl_users)
async def get_note(_, message: types.Message):
    if len(message.command) < 2:
        return await buttons.rich_reply(message, "Usage: <code>/get note_name</code>")
    name = message.command[1].lower()
    if not _NOTE_NAME.fullmatch(name):
        return await buttons.rich_reply(message, "Invalid note name.")
    content = await db.get_note(message.chat.id, name)
    if content is None:
        return await buttons.rich_reply(message, f"Note <code>#{html.escape(name)}</code> was not found.")
    safe = html.escape(content)
    await buttons.rich_reply(
        message,
        f"<blockquote><b>#{html.escape(name)}</b></blockquote><p>{safe}</p>",
        expandable=False,
    )


@app.on_message(filters.command(["notes", "savednotes"]) & filters.group & ~app.bl_users)
async def list_notes(_, message: types.Message):
    names = await db.list_notes(message.chat.id)
    if not names:
        return await buttons.rich_reply(message, "No saved notes in this group.")
    body = "".join(f"<li><code>#{html.escape(name)}</code></li>" for name in names[:100])
    await buttons.rich_reply(
        message,
        f"<h3>GROUP NOTES · {len(names)}</h3><ul>{body}</ul>"
        "<footer>Use /get note_name to open a note.</footer>",
        expandable=False,
    )


@app.on_message(filters.command(["clear"]) & filters.group & ~app.bl_users)
async def clear_note(_, message: types.Message):
    if not await _is_group_admin(message):
        return await buttons.rich_reply(message, "Only group admins can delete notes.")
    if len(message.command) < 2:
        return await buttons.rich_reply(message, "Usage: <code>/clear note_name</code>")
    name = message.command[1].lower()
    if not _NOTE_NAME.fullmatch(name):
        return await buttons.rich_reply(message, "Invalid note name.")
    deleted = await db.delete_note(message.chat.id, name)
    await buttons.rich_reply(
        message,
        f"Deleted note <code>#{html.escape(name)}</code>."
        if deleted else f"Note <code>#{html.escape(name)}</code> was not found.",
    )
