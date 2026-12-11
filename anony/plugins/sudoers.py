# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import app, db, lang
from anony.helpers import buttons, user_mention, utils


@app.on_message(filters.command(["addsudo", "delsudo", "rmsudo"]) & filters.user(app.owner))
@lang.language()
async def _sudo(_, m: types.Message):
    user = await utils.extract_user(m)
    if not user:
        return await buttons.rich_reply(m, m.lang["user_not_found"])

    if m.command[0] == "addsudo":
        if user.id in app.sudoers:
            return await buttons.rich_reply(m, m.lang["sudo_already"].format(user_mention(user)))

        app.sudoers.add(user.id)
        await db.add_sudo(user.id)
        await buttons.rich_reply(m, m.lang["sudo_added"].format(user_mention(user)))
    else:
        if user.id not in app.sudoers:
            return await buttons.rich_reply(m, m.lang["sudo_not"].format(user_mention(user)))

        app.sudoers.discard(user.id)
        await db.del_sudo(user.id)
        await buttons.rich_reply(m, m.lang["sudo_removed"].format(user_mention(user)))


o_mention = None

@app.on_message(filters.command(["listsudo", "sudolist"]))
@lang.language()
async def _listsudo(_, m: types.Message):
    global o_mention
    sent = await buttons.rich_reply(m, m.lang["sudo_fetching"])

    if not o_mention:
        o_mention = user_mention(await app.get_users(app.owner))
    txt = m.lang["sudo_owner"].format(o_mention)
    sudoers = await db.get_sudoers()
    if sudoers:
        txt += m.lang["sudo_users"]

    for user_id in sudoers:
        try:
            user = user_mention(await app.get_users(user_id))
            txt += f"\n- {user}"
        except Exception:
            continue

    await buttons.rich_edit(sent, txt)
