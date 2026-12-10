# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import time
import psutil

from pyrogram import filters, types
from pyrogram.errors import ChatSendMediaForbidden, ChatSendPhotosForbidden
from anony import app, anon, boot, config, lang
from anony.helpers import buttons


@app.on_message(filters.command(["alive", "ping"]) & ~app.bl_users)
@lang.language()
async def _ping(_, m: types.Message):
    start = time.time()
    sent = await m.reply_text(m.lang["pinging"])
    get_time = lambda s: (lambda r: (f"{r[-1]}, " if r[-1][:-4] != "0" else "") + ":".join(reversed(r[:-1])))([f"{v}{u}" for v, u in zip([s%60, (s//60)%60, (s//3600)%24, s//86400], ["s", "m", "h", "days"])])
    uptime = get_time(int(time.time() - boot))
    latency = round((time.time() - start) * 1000, 2)
    stats = m.lang["ping_pong"].format(
        latency,
        uptime,
        psutil.cpu_percent(interval=0),
        psutil.virtual_memory().percent,
        psutil.disk_usage("/").percent,
        await anon.ping(),
    )
    media_blocks = [
        types.InputRichMessageMedia(
            id="ping_cover",
            media=types.InputMediaPhoto(media=config.PING_IMG),
        )
    ] if config.PING_IMG else None
    image = '<img src="tg://photo?id=ping_cover"/>' if media_blocks else ""
    content = (
        image
        + "<h2>⚡ ZEBORAX SYSTEM STATUS</h2>"
        + f"<blockquote expandable>{stats}</blockquote>"
        + "<footer>LIVE RESPONSE  •  SYSTEM HEALTH</footer>"
    )
    try:
        await buttons.rich_edit(
            sent,
            content,
            reply_markup=buttons.ping_markup(m.lang["support"]),
            expandable=False,
            native_buttons=True,
            media=media_blocks,
        )
    except (ChatSendMediaForbidden, ChatSendPhotosForbidden):
        await buttons.rich_edit(
            sent,
            content.replace(image, ""),
            reply_markup=buttons.ping_markup(m.lang["support"]),
            expandable=False,
            native_buttons=True,
        )
