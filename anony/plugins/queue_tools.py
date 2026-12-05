# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

from pyrogram import filters, types

from anony import app, db, lang, queue
from anony.helpers import can_manage_vc


@app.on_message(filters.command("shuffle") & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def shuffle_queue(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await m.reply_text(m.lang["not_playing"])

    count = queue.shuffle_upcoming(m.chat.id)
    if not count:
        return await m.reply_text("There are not enough upcoming tracks to shuffle.")
    await m.reply_text(f"Shuffled {count} upcoming track(s).")


@app.on_message(filters.command(["clearqueue", "clearq"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def clear_queue(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await m.reply_text(m.lang["not_playing"])

    count = queue.clear_upcoming(m.chat.id)
    if not count:
        return await m.reply_text("There are no upcoming tracks to clear.")
    await m.reply_text(f"Cleared {count} upcoming track(s). Current track is still playing.")
