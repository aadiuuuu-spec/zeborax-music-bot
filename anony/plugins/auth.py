# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import time

from pyrogram import filters, types

from anony import app, db, lang
from anony.helpers import admin_check, buttons, is_admin, user_mention, utils


@app.on_message(filters.command(["auth", "unauth"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def _auth(_, m: types.Message):
    user = await utils.extract_user(m)
    if not user:
        return await buttons.rich_reply(m, m.lang["user_not_found"])

    if m.command[0] == "auth":
        if await is_admin(m.chat.id, user.id):
            return await buttons.rich_reply(m, m.lang["auth_is_admin"])

        await db.add_auth(m.chat.id, user.id)
        await buttons.rich_reply(m, m.lang["auth_added"].format(user_mention(user)))
    else:
        await db.rm_auth(m.chat.id, user.id)
        await buttons.rich_reply(m, m.lang["auth_removed"].format(user_mention(user)))


@app.on_message(filters.command(["authlist"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def _authlist(_, m: types.Message):
    auth = await db._get_auth(m.chat.id)
    if not auth:
        return await buttons.rich_reply(m, m.lang["auth_empty"])

    auth_txt = m.lang["auth_list"].format(m.chat.title)
    for i, user in enumerate(auth, start=1):
        auth_txt += f"\n{i}. {user_mention(user)}"
    await buttons.rich_reply(m, auth_txt)


rel_hist = {}

@app.on_message(filters.command(["admincache", "reload"]) & filters.group & ~app.bl_users)
@lang.language()
async def _admincache(_, m: types.Message):
    if m.from_user.id in rel_hist:
        if time.time() < rel_hist[m.from_user.id]:
            return await buttons.rich_reply(m, m.lang["admin_cache_wait"])

    rel_hist[m.from_user.id] = time.time() + 600
    sent = await buttons.rich_reply(m, m.lang["admin_cache_reloading"])
    await db.get_admins(m.chat.id, reload=True)
    await buttons.rich_edit(sent, m.lang["admin_cache_reloaded"])
