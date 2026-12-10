"""Personal track library: save tracks from the player and replay them later."""

import html

from pyrogram import filters, types

from anony import app, db, lang
from anony.helpers import buttons


@app.on_message(filters.command(["favs", "favorites"]) & filters.group & ~app.bl_users)
@lang.language()
async def show_favorites(_, message: types.Message):
    if not message.from_user:
        return
    tracks = await db.get_favorites(message.from_user.id)
    if not tracks:
        return await buttons.rich_reply(
            message,
            "<h2>♡ YOUR MUSIC LIBRARY</h2>"
            "<blockquote>No saved tracks yet. Use <b>♡ Save to Favorites</b> "
            "on any active YouTube player card to build your personal library.</blockquote>",
            expandable=False,
        )

    rows = []
    for track in tracks[:20]:
        title = html.escape(str(track.get("title") or "Unknown track"))
        url = html.escape(str(track.get("url") or ""), quote=True)
        duration = html.escape(str(track.get("duration") or ""))
        track_id = html.escape(str(track.get("id") or ""))
        link = f'<a href="{url}">{title}</a>' if url else title
        rows.append(
            f"<li><b>{link}</b>"
            + (f" <i>· {duration}</i>" if duration else "")
            + f"<br><code>/playfav {track_id}</code></li>"
        )

    text = (
        "<h2>♡ YOUR MUSIC LIBRARY</h2>"
        f"<blockquote>{len(tracks)} SAVED TRACKS</blockquote>"
        "<ol>" + "".join(rows) + "</ol>"
        "<footer>Copy a /playfav command and send it in this group to play that track.</footer>"
    )
    if len(tracks) > 20:
        text += "<footer>Showing your 20 most recently saved tracks.</footer>"
    await buttons.rich_reply(message, text, expandable=False)


@app.on_message(filters.command("unfav") & filters.group & ~app.bl_users)
@lang.language()
async def remove_favorite(_, message: types.Message):
    if not message.from_user:
        return
    if len(message.command) < 2:
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> <code>/unfav TRACK_ID</code>",
            expandable=False,
        )
    removed = await db.remove_favorite(message.from_user.id, message.command[1])
    text = (
        "✓ Track removed from your library."
        if removed
        else "That track is not in your personal library."
    )
    await buttons.rich_reply(message, text, expandable=False)
