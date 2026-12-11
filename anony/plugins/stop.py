# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import anon, app, db, lang, logger
from anony.helpers import buttons, can_manage_vc
from anony.helpers._text import clean_requester
from anony.user_text import user_mention


@app.on_message(filters.command(["end", "stop"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _stop(_, m: types.Message):
    if len(m.command) > 1:
        return

    call = await db.get_call(m.chat.id)
    await anon.stop(m.chat.id)
    if not call:
        return await buttons.rich_reply(m, m.lang["not_playing"])

    display_name = clean_requester(user_mention(m.from_user))
    ended_text = m.lang["play_stopped"].format(display_name)
    try:
        await buttons.rich_reply(
            m,
            f"<blockquote><h3>⏹ STREAM ENDED</h3><p>{ended_text}</p></blockquote>",
            native_buttons=False,
            fallback=False,
        )
    except Exception as exc:
        logger.warning(f"Rich /end message failed in {m.chat.id}: {exc}")
        await m.reply_text(
            "⏹ STREAM ENDED\n" + buttons._legacy_text(ended_text),
            quote=True,
        )
