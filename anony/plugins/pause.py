# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import anon, app, db, lang, queue
from anony.helpers import buttons, can_manage_vc, user_mention


@app.on_message(filters.command(["pause"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _pause(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])

    if not await db.playing(m.chat.id):
        return await buttons.rich_reply(m, m.lang["play_already_paused"])

    await anon.pause(m.chat.id)
    media = queue.get_current(m.chat.id)
    if media and media.message_id:
        try:
            player_message = await app.get_messages(m.chat.id, media.message_id)
            if player_message:
                await anon.update_player_card(
                    player_message,
                    m.chat.id,
                    status=m.lang["paused"],
                    action=m.lang["play_paused"].format(user_mention(m.from_user)),
                    playing=False,
                )
        except Exception:
            pass
    await buttons.rich_reply(m, 
        text=m.lang["play_paused"].format(user_mention(m.from_user)),
        reply_markup=buttons.controls(m.chat.id, playing=False),
    )
