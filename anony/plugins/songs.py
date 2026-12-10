"""Multi-result YouTube song search with direct result links."""

import html

from pyrogram import enums, filters, types

from anony import app, lang, yt
from anony.helpers import buttons


@app.on_message(filters.command("song") & filters.group & ~app.bl_users)
@lang.language()
async def song_search(_, message: types.Message):
    if not message.from_user:
        return
    if len(message.command) < 2:
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> <code>/song song name</code>",
            expandable=False,
        )

    query = " ".join(message.command[1:]).strip()
    status = await buttons.rich_reply(
        message,
        f"<h2>⌕ SEARCHING TRACKS</h2><blockquote>{html.escape(query)}</blockquote>",
        expandable=False,
    )
    tracks = await yt.search_many(query, limit=8)
    if not tracks:
        return await buttons.rich_edit(
            status,
            "<h2>NO RESULTS FOUND</h2>"
            "<blockquote>Try a shorter song title or include the artist name.</blockquote>",
            expandable=False,
        )

    rows = []
    keyboard = []
    for index, track in enumerate(tracks, start=1):
        title = html.escape(str(track.title or "Unknown track"))
        channel = html.escape(str(track.channel_name or "Unknown artist"))
        duration = html.escape(str(track.duration or ""))
        url = html.escape(str(track.url or ""), quote=True)
        rows.append(
            f'<li><a href="{url}"><b>{title}</b></a><br>'
            f"<i>{channel}"
            + (f" · {duration}" if duration else "")
            + "</i></li>"
        )
        keyboard.append([
            buttons.ikb(
                text=f"▶ Open {index}",
                url=track.url,
                style=enums.ButtonStyle.SUCCESS,
            )
        ])

    await buttons.rich_edit(
        status,
        "<h2>♫ SONG SEARCH RESULTS</h2>"
        f"<blockquote>QUERY: <b>{html.escape(query)}</b><br>"
        f"FOUND: <b>{len(tracks)} TRACKS</b></blockquote>"
        "<ol>" + "".join(rows) + "</ol>"
        "<footer>Open a result, copy its YouTube link, then use /play in this group.</footer>",
        reply_markup=buttons.ikm(keyboard),
        native_buttons=True,
        expandable=False,
    )
