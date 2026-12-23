"""Queue management commands that preserve the currently playing track."""

from pyrogram import filters, types

from anony import anon, app, db, lang, queue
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

@app.on_message(filters.command(["move"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _move(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])

    if (
        len(m.command) != 3
        or not m.command[1].isdigit()
        or not m.command[2].isdigit()
    ):
        return await buttons.rich_reply(
            m,
            "Uꜱᴀɢᴇ: /move [ꜰʀᴏᴍ] [ᴛᴏ]\n"
            "Pᴏsɪᴛɪᴏɴs ᴀʀᴇ ᴄᴏᴜɴᴛᴇᴅ ᴀꜰᴛᴇʀ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ.",
        )

    source, destination = int(m.command[1]), int(m.command[2])
    if not queue.move_upcoming(m.chat.id, source, destination):
        upcoming = max(len(queue.get_queue(m.chat.id)) - 1, 0)
        return await buttons.rich_reply(
            m,
            f"Iɴᴠᴀʟɪᴅ ᴏʀ ᴜɴᴄʜᴀɴɢᴇᴅ ǫᴜᴇᴜᴇ ᴘᴏsɪᴛɪᴏɴ. "
            f"Uᴘᴄᴏᴍɪɴɢ ᴛʀᴀᴄᴋs: {upcoming}.",
        )

    await buttons.rich_reply(
        m,
        f"↕️ Mᴏᴠᴇᴅ ǫᴜᴇᴜᴇ ᴛʀᴀᴄᴋ #{source} ᴛᴏ #{destination}. "
        "Tʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ ᴡᴀs ɴᴏᴛ ᴄʜᴀɴɢᴇᴅ.",
    )



@app.on_message(filters.command(["remove", "qremove"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _remove_upcoming(_, m: types.Message):
    if len(m.command) != 2 or not m.command[1].isdigit():
        return await buttons.rich_reply(m, "Usage: <code>/remove queue_position</code>")
    position = int(m.command[1])
    removed = queue.remove_upcoming(m.chat.id, position)
    if not removed:
        return await buttons.rich_reply(
            m, "Invalid position. Positions start at 1 after the current track."
        )
    await buttons.rich_reply(
        m, f"Removed <b>{removed.title}</b> from upcoming position #{position}."
    )


@app.on_message(filters.command(["skipto", "jump"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _skip_to(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])
    if len(m.command) != 2 or not m.command[1].isdigit():
        return await buttons.rich_reply(m, "Usage: <code>/skipto queue_position</code>")
    position = int(m.command[1])
    selected = queue.move_to_front(m.chat.id, position)
    if not selected:
        return await buttons.rich_reply(
            m, "Invalid position. Positions start at 1 after the current track."
        )
    await anon.play_next(m.chat.id)
    await buttons.rich_reply(m, f"Jumped to <b>{selected.title}</b>.")
