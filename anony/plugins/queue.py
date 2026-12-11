# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import html

from pyrogram import filters, types

from anony import app, config, db, lang, queue, thumb
from anony.helpers import Track, buttons


@app.on_message(filters.command(["queue", "playing"]) & filters.group & ~app.bl_users)
@lang.language()
async def _queue_func(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await buttons.rich_reply(m, m.lang["not_playing"])

    _reply = await m.reply_text(m.lang["queue_fetching"])
    _queue = queue.get_queue(m.chat.id)
    _media = _queue[0]
    _thumb = (
        await thumb.generate(_media)
        if isinstance(_media, Track)
        else config.DEFAULT_THUMB
    ) if config.THUMB_GEN else None
    media_blocks = None
    media_html = ""
    upload = None
    if _thumb:
        try:
            rich_media, upload = await buttons.prepare_rich_photo(
                m.chat.id, _thumb, "queue_cover"
            )
            # Remove the temporary upload before editing the final queue card.
            await buttons.delete_temporary_upload(upload)
            upload = None
            media_blocks = [rich_media]
            media_html = '<figure><img src="tg://photo?id=queue_cover"/><figcaption>♫ ᴢᴇᴠᴏʀᴀX ᴍᴜsɪᴄ • ᴘʟᴀʏʙᴀᴄᴋ ǫᴜᴇᴜᴇ</figcaption></figure>'
        except Exception:
            media_blocks = None
            media_html = ""

    _text = (
        "<blockquote expandable>"
        + media_html
        + "<h2>🎧 ɴᴏᴡ ᴘʟᴀʏɪɴɢ</h2>"
        + "<blockquote>"
        + "♫ ᴢᴇᴠᴏʀᴀX ᴍᴜsɪᴄ • ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ<br>"
        + f'🎶 <b>ᴛʀᴀᴄᴋ:</b> <a href="{html.escape(str(_media.url or ""), quote=True)}">{html.escape(str(_media.title or "Unknown")[:50])}</a><br>'
        + f"⏱ <b>ᴅᴜʀᴀᴛɪᴏɴ:</b> {html.escape(str(_media.duration or '0:00'))}<br>"
        + f"👤 <b>ʀᴇǫᴜᴇsᴛᴇᴅ ʙʏ:</b> {html.escape(str(_media.user or 'Unknown'))}"
        + "</blockquote>"
        + "</blockquote>"
    )
    _queue.pop(0)

    if _queue:
        _text += (
            f"<details><summary>UP NEXT · {len(_queue)}</summary>"
            "<blockquote expandable>"
        )
        for i, media in enumerate(_queue, start=1):
            if i == 15:
                break
            _text += m.lang["queue_item"].format(
                i + 1, media.title, media.duration
            )
        _text += "</blockquote></details>"

    _playing = await db.playing(m.chat.id)
    _buttons = buttons.queue_markup(
        m.chat.id,
        m.lang["playing"] if _playing else m.lang["paused"],
        _playing,
    )
    try:
        try:
            await buttons.rich_edit(
                _reply,
                _text,
                reply_markup=_buttons,
                expandable=False,
                native_buttons=True,
                media=media_blocks,
            )
        except Exception:
            # A queue card must never fail just because Rich Message media did.
            await buttons.rich_edit(
                _reply,
                _text.replace(media_html, ""),
                reply_markup=_buttons,
                expandable=False,
                native_buttons=True,
            )
    finally:
        await buttons.delete_temporary_upload(upload)
