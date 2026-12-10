"""Personal track library: save tracks from the player and replay them later."""

import html

from pyrogram import enums, filters, types

from anony import app, db, lang
from anony.helpers import buttons


@app.on_message(filters.command(["favs", "favorites"]) & filters.group & ~app.bl_users)
@lang.language()
async def show_favorites(_, message: types.Message):
    tracks = await db.get_favorites(message.from_user.id)
    if not tracks:
        return await buttons.rich_reply(
            message,
            "<h2>♡ YOUR MUSIC LIBRARY</h2>"
            "<blockquote>No saved tracks yet. Use <b>♡ Save to Favorites</b> "
            "on any active player card to build your personal library.</blockquote>",
            expandable=False,
        )

    visible = tracks[:15]
    rows = []
    for index, track in enumerate(visible, start=1):
        title = html.escape(str(track.get("title") or "Unknown track"))
        url = html.escape(str(track.get("url") or ""), quote=True)
        duration = html.escape(str(track.get("duration") or ""))
        link = f'<a href="{url}">{title}</a>' if url else title
        rows.append(
            f"<li><b>{link}</b>"
            + (f" <i>· {duration}</i>" if duration else "")
            + "</li>"
        )

    keyboard = buttons.ikm([
        [
            buttons.ikb(
                text=f"▶ Play {index}",
                callback_data=f"favorites play {message.from_user.id} {track['id']}",
                style=enums.ButtonStyle.SUCCESS,
            )
        ]
        for index, track in enumerate(visible, start=1)
    ])
    text = (
        "<h2>♡ YOUR MUSIC LIBRARY</h2>"
        f"<blockquote>{len(tracks)} SAVED TRACKS</blockquote>"
        "<ol>" + "".join(rows) + "</ol>"
        "<footer>Use /unfav TRACK_ID to remove a saved track.</footer>"
    )
    if len(tracks) > len(visible):
        text += f"<footer>Showing the latest {len(visible)} tracks.</footer>"
    await buttons.rich_reply(
        message,
        text,
        reply_markup=keyboard,
        native_buttons=True,
        expandable=False,
    )


@app.on_message(filters.command("unfav") & filters.group & ~app.bl_users)
@lang.language()
async def remove_favorite(_, message: types.Message):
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
