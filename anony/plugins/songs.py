"""Interactive multi-result song search and one-tap queue selection."""

import html
import time
from secrets import token_hex

from pyrogram import enums, filters, types

from anony import anon, app, db, lang, queue, yt
from anony.helpers import buttons

_SEARCH_CACHE: dict[str, tuple[int, float, list]] = {}


@app.on_message(filters.command("song") & filters.group & ~app.bl_users)
@lang.language()
@checkUB
async def song_search(_, message: types.Message):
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

    key = f"{message.from_user.id}_{token_hex(3)}"
    if len(_SEARCH_CACHE) >= 100:
        _SEARCH_CACHE.pop(next(iter(_SEARCH_CACHE)))
    _SEARCH_CACHE[key] = (message.from_user.id, time.monotonic(), tracks)

    rows = []
    keyboard = []
    for index, track in enumerate(tracks, start=1):
        title = html.escape(str(track.title or "Unknown track"))
        channel = html.escape(str(track.channel_name or "Unknown artist"))
        duration = html.escape(str(track.duration or ""))
        rows.append(
            f"<li><b>{title}</b><br><i>{channel}"
            + (f" · {duration}" if duration else "")
            + "</i></li>"
        )
        keyboard.append([
            buttons.ikb(
                text=f"▶ {index}. {str(track.title or 'Track')[:32]}",
                callback_data=f"songpick {key} {index - 1}",
                style=enums.ButtonStyle.SUCCESS,
            )
        ])
    keyboard.append([
        buttons.ikb(
            text="✕ Close",
            callback_data=f"songpick close {key}",
            style=enums.ButtonStyle.DANGER,
        )
    ])

    await buttons.rich_edit(
        status,
        "<h2>♫ SONG SEARCH RESULTS</h2>"
        f"<blockquote>QUERY: <b>{html.escape(query)}</b><br>"
        f"FOUND: <b>{len(tracks)} TRACKS</b></blockquote>"
        "<ol>" + "".join(rows) + "</ol>"
        "<footer>Choose a result to play it or add it to the queue.</footer>",
        reply_markup=buttons.ikm(keyboard),
        native_buttons=True,
        expandable=False,
    )


@app.on_callback_query(filters.regex(r"^songpick ") & ~app.bl_users)
@lang.language()
async def song_pick(_, query: types.CallbackQuery):
    args = query.data.split()
    if len(args) < 3:
        return await query.answer("This search has expired.", show_alert=True)

    if args[1] == "close":
        key = args[2]
        cached = _SEARCH_CACHE.get(key)
        if cached and cached[0] != query.from_user.id:
            return await query.answer("This search belongs to another user.", show_alert=True)
        _SEARCH_CACHE.pop(key, None)
        await query.answer("Search closed.")
        return await query.message.delete()

    key, index = args[1], int(args[2])
    cached = _SEARCH_CACHE.get(key)
    if not cached or time.monotonic() - cached[1] > 600:
        _SEARCH_CACHE.pop(key, None)
        return await query.answer("This search has expired. Run /song again.", show_alert=True)

    owner_id, _, tracks = cached
    if query.from_user.id != owner_id:
        return await query.answer("Only the person who searched can select a track.", show_alert=True)
    if index < 0 or index >= len(tracks):
        return await query.answer("Invalid search result.", show_alert=True)

    track = tracks[index]
    track.user = query.from_user.mention
    chat_id = query.message.chat.id
    if await db.get_play_mode(chat_id):
        admins = await db.get_admins(chat_id)
        if (
            query.from_user.id not in admins
            and not await db.is_auth(chat_id, query.from_user.id)
            and query.from_user.id not in app.sudoers
        ):
            return await query.answer(
                query.lang["play_admin"],
                show_alert=True,
            )

    position = queue.add(chat_id, track)
    _SEARCH_CACHE.pop(key, None)

    if position != 0 or await db.get_call(chat_id):
        await query.answer("Added to the queue.")
        return await buttons.rich_edit(
            query.message,
            "<h2>♫ TRACK ADDED TO QUEUE</h2>"
            f"<blockquote><b>{html.escape(str(track.title))}</b><br>"
            f"QUEUE POSITION: <b>#{position}</b></blockquote>",
            expandable=False,
        )

    await query.answer("Preparing playback…")
    track.message_id = query.message.id
    track.file_path = await yt.download(track.id, video=track.video)
    await anon.play_media(chat_id=chat_id, message=query.message, media=track)
