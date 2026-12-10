"""Queue management commands that preserve the currently playing track."""

from pyrogram import filters, types

from anony import app, db, lang, queue
from anony.helpers import buttons, can_manage_vc


@app.on_message(filters.command(["shuffle"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _shuffle(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])

    count = queue.shuffle_upcoming(m.chat.id)
    if not count:
        return await buttons.rich_reply(m, 
            "Nᴏᴛ ᴇɴᴏᴜɢʜ ᴜᴘᴄᴏᴍɪɴɢ ᴛʀᴀᴄᴋs ᴛᴏ sʜᴜꜰꜰʟᴇ."
        )

    await buttons.rich_reply(m, 
        f"🔀 Sʜᴜꜰꜰʟᴇᴅ {count} ᴜᴘᴄᴏᴍɪɴɢ ᴛʀᴀᴄᴋs.\n"
        "Cᴜʀʀᴇɴᴛʟʏ ᴘʟᴀʏɪɴɢ ᴛʀᴀᴄᴋ ᴡᴀs ɴᴏᴛ ᴄʜᴀɴɢᴇᴅ."
    )


@app.on_message(filters.command(["clearqueue", "clearq"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _clear_queue(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])

    count = queue.clear_upcoming(m.chat.id)
    if not count:
        return await buttons.rich_reply(m, "Tʜᴇ ǫᴜᴇᴜᴇ ʜᴀs ɴᴏ ᴜᴘᴄᴏᴍɪɴɢ ᴛʀᴀᴄᴋs.")

    await buttons.rich_reply(m, 
        f"🗑 Cʟᴇᴀʀᴇᴅ {count} ᴜᴘᴄᴏᴍɪɴɢ ᴛʀᴀᴄᴋs. "
        "Cᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ ᴄᴏɴᴛɪɴᴜᴇs ᴘʟᴀʏɪɴɢ."
    )
