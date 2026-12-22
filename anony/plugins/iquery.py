"""Responsive inline YouTube music search with safe metadata rendering."""

import asyncio
import html

from py_yt import VideosSearch
from pyrogram import types

from anony import app
from anony.helpers import buttons


@app.on_inline_query(~app.bl_users)
async def inline_query_handler(_, query: types.InlineQuery):
    text = (query.query or "").strip()
    if not text:
        return
    try:
        search = VideosSearch(text, limit=20, with_live=False)
        payload = await asyncio.wait_for(search.next(), timeout=8)
        results = (payload or {}).get("result", [])
        answers = []
        for video in results:
            title = str(video.get("title") or "Unknown title")
            duration = str(video.get("duration") or "N/A")
            views = str((video.get("viewCount") or {}).get("short") or "N/A")
            thumbnails = video.get("thumbnails") or []
            thumbnail = str(thumbnails[0].get("url") or "").split("?")[0] if thumbnails else ""
            channel_data = video.get("channel") or {}
            channel = str(channel_data.get("name") or "Unknown channel")
            channel_link = str(channel_data.get("link") or "https://youtube.com")
            link = str(video.get("link") or "")
            published = str(video.get("publishedTime") or "N/A")
            if not thumbnail or not link.startswith(("https://", "http://")):
                continue

            caption = (
                f"<b>Title:</b> <a href=\"{html.escape(link, quote=True)}\">{html.escape(title[:250])}</a>\n\n"
                f"<b>Duration:</b> {html.escape(duration)}\n"
                f"<b>Views:</b> <code>{html.escape(views)}</code>\n"
                f"<b>Channel:</b> <a href=\"{html.escape(channel_link, quote=True)}\">{html.escape(channel)}</a>\n"
                f"<b>Published:</b> {html.escape(published)}\n\n"
                "<i>Search results · ZevoraX Music</i>"
            )
            answers.append(
                types.InlineQueryResultPhoto(
                    photo_url=thumbnail,
                    title=title[:250],
                    description=f"{views} · {duration} · {channel}"[:250],
                    caption=caption,
                    reply_markup=buttons.yt_key(link),
                )
            )
        await app.answer_inline_query(
            query.id,
            results=answers,
            cache_time=15,
            is_personal=True,
        )
    except asyncio.CancelledError:
        raise
    except Exception:
        try:
            await app.answer_inline_query(
                query.id,
                results=[],
                cache_time=3,
                is_personal=True,
            )
        except Exception:
            pass
