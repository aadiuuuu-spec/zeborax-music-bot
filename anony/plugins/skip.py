# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import anon, app, db, lang
from anony.helpers import buttons, can_manage_vc, user_mention


@app.on_message(filters.command(["skip", "next"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _skip(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])

    await anon.play_next(m.chat.id)
    await buttons.rich_reply(m, 
        f"<blockquote>{m.lang['play_skipped'].format(user_mention(m.from_user))}</blockquote>"
    )
