# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import html
import random
from pathlib import Path

from pyrogram import filters, types

from anony import anon, app, config, db, lang, queue, tg, yt
from anony.helpers import Track, buttons, user_mention, utils
from anony.helpers._text import clean_requester, clean_track_title
from anony.helpers._play import checkUB


def playlist_to_queue(chat_id: int, tracks: list) -> str:
    items = []
    for track in tracks:
        pos = queue.add(chat_id, track)
        items.append(
            f'<li value="{pos}">{html.escape(str(track.title))}</li>'
        )
    return (
        f"<details><summary>PLAYLIST QUEUED · {len(items)} TRACKS</summary>"
        "<ol>" + "".join(items) + "</ol></details>"
    )

@app.on_message(
    filters.command(["play", "playforce", "vplay", "vplayforce", "playfav", "live", "vlive", "cplay", "cvplay"])
    & (filters.group | filters.channel)
    & ~app.bl_users
)
@lang.language()
@checkUB
async def play_hndlr(
    _,
    m: types.Message,
    force: bool = False,
    m3u8: bool = False,
    video: bool = False,
    url: str = None,
    assistant_join_task=None,
) -> None:
    sent = await m.reply_text(random.choice(["🔍", "🦋", "✨", "🌙", "💫"]))
    file = None
    mention = user_mention(m.from_user) if m.from_user else html.escape(m.chat.title or "Channel")
    media = tg.get_media(m.reply_to_message) if m.reply_to_message else None
    tracks = []

    if m.command[0] == "playfav":
        if len(m.command) < 2:
            return await buttons.rich_edit(
                sent,
                "<b>Usage:</b> <code>/playfav TRACK_ID</code>",
                expandable=False,
            )
        if not m.from_user:
            return await buttons.rich_edit(sent, "Favorites are available in user chats and groups.")
        saved = await db.get_favorite(m.from_user.id, m.command[1])
        if not saved:
            return await buttons.rich_edit(
                sent,
                "That track is not in your personal favorites.",
                expandable=False,
            )
        file = Track(
            id=str(saved["id"]),
            title=saved.get("title") or "Unknown track",
            url=saved.get("url") or "",
            duration=saved.get("duration") or "00:00",
            duration_sec=utils.to_seconds(saved.get("duration") or "00:00"),
            thumbnail=saved.get("thumbnail") or None,
            video=bool(saved.get("video", False)),
        )
        file.message_id = sent.id
        video = file.video

    elif media:
        setattr(sent, "lang", m.lang)
        file = await tg.download(m.reply_to_message, sent)

    elif m3u8:
        file = await tg.process_m3u8(url, sent.id, video)

    elif url:
        if m.command[0] in {"live", "vlive"}:
            file = await yt.resolve_live(url, sent.id, video=video)
            if not file:
                return await buttons.rich_edit(
                    sent,
                    "This URL is not a supported active YouTube live stream.",
                    expandable=False,
                )
        elif yt.valid(url):
            if "playlist" in url:
                await buttons.rich_edit(sent, m.lang["playlist_fetch"])
                tracks = await yt.playlist(
                    config.PLAYLIST_LIMIT, mention, url, video
                )

                if not tracks:
                    return await buttons.rich_edit(sent, m.lang["playlist_error"])

                file = tracks.pop(0)
                file.message_id = sent.id
            else:
                file = await yt.search(url, sent.id, video=video)
        else:
            await buttons.rich_edit(
                sent,
                "<b>Resolving music link…</b>\n"
                "Checking whether this platform link can be matched to a playable track.",
                expandable=False,
            )
            tracks = await yt.resolve_external(
                url,
                sent.id,
                video=video,
                limit=config.PLAYLIST_LIMIT,
            )
            if tracks:
                file = tracks.pop(0)
                file.message_id = sent.id

        if not file:
            return await buttons.rich_edit(
                sent,
                m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )

    elif len(m.command) >= 2:
        query = " ".join(m.command[1:])
        file = await yt.search(query, sent.id, video=video)
        if not file:
            return await buttons.rich_edit(sent, 
                m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )

    if not file:
        return await buttons.rich_edit(sent, m.lang["play_usage"])

    if file.duration_sec > config.DURATION_LIMIT:
        return await buttons.rich_edit(sent, 
            m.lang["play_duration_limit"].format(config.DURATION_LIMIT // 60)
        )

    if await db.is_logger() and m.from_user:
        await utils.play_log(m, sent.link, file.title, file.duration)

    file.user = mention
    if force:
        queue.force_add(m.chat.id, file)
    else:
        position = queue.add(m.chat.id, file)

        if position != 0 or await db.get_call(m.chat.id):
            await buttons.rich_edit(
                sent,
                m.lang["play_queued"].format(
                    position,
                    html.escape(str(file.url or ""), quote=True),
                    html.escape(clean_track_title(file.title)),
                    html.escape(clean_requester(mention)),
                ),
                reply_markup=buttons.play_queued(
                    m.chat.id, file.id, m.lang["play_now"]
                ),
                native_buttons=True,
            )
            if tracks:
                added = playlist_to_queue(m.chat.id, tracks)
                await app.send_rich_message(
                    chat_id=m.chat.id,
                    rich_message=types.InputRichMessage(
                        html=m.lang["playlist_queued"].format(len(tracks)) + added
                    ),
                )
            return

    if not file.file_path:
        fname = f"downloads/{file.id}.{'mp4' if video else 'webm'}"
        if Path(fname).exists():
            file.file_path = fname
        else:
            # Keep the initial emoji message visible until playback starts.
            file.file_path = await yt.download(file.id, video=video)

    if assistant_join_task is not None and not await assistant_join_task:
        return

    await anon.play_media(chat_id=m.chat.id, message=sent, media=file)
    if not tracks:
        return
    added = playlist_to_queue(m.chat.id, tracks)
    await app.send_rich_message(
        chat_id=m.chat.id,
        rich_message=types.InputRichMessage(
            html=m.lang["playlist_queued"].format(len(tracks)) + added
        ),
    )
