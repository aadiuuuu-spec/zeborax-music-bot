"""Fetch and display lyrics for the current or requested track."""

import html

import aiohttp
from pyrogram import filters, types

from anony import app, queue
from anony.helpers import buttons


LRCLIB_SEARCH = "https://lrclib.net/api/search"


@app.on_message(filters.command(["lyrics", "lyric"]) & filters.group & ~app.bl_users)
async def lyrics_command(_, message: types.Message):
    query = " ".join(message.command[1:]).strip()
    if not query:
        current = queue.get_current(message.chat.id)
        if not current:
            return await buttons.rich_reply(
                message,
                "<b>Usage:</b> <code>/lyrics song name</code>\n"
                "Or use <code>/lyrics</code> while a track is playing.",
                expandable=False,
            )
        query = str(current.title or "").strip()

    if not query:
        return await buttons.rich_reply(message, "I couldn't identify the current track.")

    status = await buttons.rich_reply(
        message,
        f"<b>Searching lyrics</b>\n{html.escape(query[:180])}",
        expandable=False,
    )
    try:
        timeout = aiohttp.ClientTimeout(total=12)
        headers = {"User-Agent": "ZevoraXMusic/1.0 (Telegram music bot)"}
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(LRCLIB_SEARCH, params={"q": query}) as response:
                if response.status != 200:
                    raise RuntimeError(f"lyrics service returned HTTP {response.status}")
                results = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, RuntimeError, ValueError) as exc:
        return await buttons.rich_edit(
            status,
            f"Couldn't reach the lyrics service. Try again later.\n"
            f"<code>{html.escape(type(exc).__name__)}</code>",
            expandable=False,
        )

    if not isinstance(results, list) or not results:
        return await buttons.rich_edit(
            status,
            "No lyrics found for this track. Try adding the artist name.",
            expandable=False,
        )

    result = next(
        (item for item in results if item.get("plainLyrics") or item.get("syncedLyrics")),
        results[0],
    )
    lyrics_text = result.get("plainLyrics") or result.get("syncedLyrics") or ""
    if not lyrics_text.strip():
        return await buttons.rich_edit(status, "A match was found, but lyrics aren't available.")

    title = html.escape(str(result.get("trackName") or query))
    artist = html.escape(str(result.get("artistName") or "Unknown artist"))
    album = html.escape(str(result.get("albumName") or ""))
    body = html.escape(lyrics_text.strip())
    if len(body) > 3400:
        body = body[:3350].rsplit("\n", 1)[0] + "\n…\n<i>Lyrics shortened to fit Telegram.</i>"

    await buttons.rich_edit(
        status,
        f"<h2>♫ {title}</h2><p>{artist}"
        + (f" · {album}" if album else "")
        + f"</p><blockquote>{body}</blockquote>"
        "<footer>Lyrics provided by LRCLIB.</footer>",
        expandable=False,
    )
