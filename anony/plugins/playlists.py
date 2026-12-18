"""Personal playlist commands: create, save, inspect, queue and delete tracks."""
import html

from pyrogram import filters, types

from anony import app, config, db, lang, queue, yt
from anony.helpers import Track, buttons
from anony.core.playlists import (
    bounded_tracks,
    document_to_track,
    track_to_document,
    valid_playlist_name,
)


def _args(message):
    return (message.text or "").split(None, 2)[1:]


async def _reply(message, text):
    return await buttons.rich_reply(message, text, expandable=False)


def _safe(value):
    return html.escape(str(value or ""), quote=True)


@app.on_message(filters.command("pcreate") & filters.group & ~app.bl_users)
@lang.language()
async def _playlist_create(_, message: types.Message):
    if not message.from_user:
        return
    args = _args(message)
    if not args or not valid_playlist_name(args[0]):
        return await _reply(message, "<b>Usage:</b> <code>/pcreate NAME</code>\nName: 1–20 letters, numbers, _ or -.")
    result = await db.create_playlist(message.from_user.id, args[0], config.PLAYLIST_LIMIT)
    text = {
        "created": f"✓ Playlist <b>{_safe(args[0])}</b> created.",
        "exists": "That playlist name already exists.",
        "limit": f"You can create up to {config.PLAYLIST_LIMIT} playlists.",
    }.get(result, "Could not create the playlist. Please try again.")
    await _reply(message, text)


@app.on_message(filters.command("padd") & filters.group & ~app.bl_users)
@lang.language()
async def _playlist_add(_, message: types.Message):
    if not message.from_user:
        return
    args = _args(message)
    if not args or not valid_playlist_name(args[0]):
        return await _reply(message, "<b>Usage:</b> <code>/padd NAME [song or YouTube URL]</code>\nWithout a query, the currently playing YouTube track is saved.")
    name = args[0]
    playlist = await db.get_playlist(message.from_user.id, name)
    if not playlist:
        return await _reply(message, f"Playlist <b>{_safe(name)}</b> was not found. Create it with <code>/pcreate { _safe(name) }</code>.")
    query = args[1].strip() if len(args) > 1 else ""
    if query:
        track = await yt.search(query, message.id)
        if not track:
            return await _reply(message, "No matching YouTube track found.")
    else:
        track = queue.get_current(message.chat.id)
        if not isinstance(track, Track):
            return await _reply(message, "No YouTube track is currently playing. Add a search query after the playlist name.")
    if track.duration_sec and track.duration_sec > config.DURATION_LIMIT:
        return await _reply(message, f"Track exceeds the {config.DURATION_LIMIT // 60}-minute limit.")
    result = await db.add_playlist_track(message.from_user.id, name, track_to_document(track), config.PLAYLIST_SONG_LIMIT)
    text = {
        "added": f"✓ Added <b>{_safe(track.title)}</b> to <b>{_safe(name)}</b>.",
        "duplicate": "That track is already in this playlist.",
        "full": f"Playlist limit reached ({config.PLAYLIST_SONG_LIMIT} tracks).",
    }.get(result, "Could not save this track.")
    await _reply(message, text)


@app.on_message(filters.command("pview") & filters.group & ~app.bl_users)
@lang.language()
async def _playlist_view(_, message: types.Message):
    if not message.from_user:
        return
    args = _args(message)
    playlists = await db.get_playlists(message.from_user.id)
    if not args:
        if not playlists:
            return await _reply(message, "You have no playlists yet. Create one with <code>/pcreate NAME</code>.")
        rows = [
            f"<li><b>{_safe(item.get('name'))}</b> — {len(item.get('tracks', []))} tracks</li>"
            for item in playlists
        ]
        return await _reply(message, "<h3>🎵 YOUR PLAYLISTS</h3><ol>" + "".join(rows) + "</ol><i>Use /pview NAME to inspect a playlist.</i>")
    if not valid_playlist_name(args[0]):
        return await _reply(message, "Usage: <code>/pview NAME</code>")
    playlist = await db.get_playlist(message.from_user.id, args[0])
    if not playlist:
        return await _reply(message, "Playlist not found.")
    tracks = playlist.get("tracks", [])
    if not tracks:
        return await _reply(message, f"<h3>{_safe(playlist['name'])}</h3><i>This playlist is empty.</i>")
    rows = [
        f"<li><b>{index}.</b> {_safe(track.get('title'))} <i>· {_safe(track.get('duration'))}</i></li>"
        for index, track in enumerate(tracks[:30], 1)
    ]
    return await _reply(message, f"<h3>🎵 {_safe(playlist['name'])}</h3><blockquote>{len(tracks)} saved tracks</blockquote><ol>" + "".join(rows) + "</ol>")


@app.on_message(filters.command("premove") & filters.group & ~app.bl_users)
@lang.language()
async def _playlist_remove(_, message: types.Message):
    if not message.from_user:
        return
    args = _args(message)
    if len(args) < 2 or not valid_playlist_name(args[0]) or not args[1].isdigit():
        return await _reply(message, "<b>Usage:</b> <code>/premove NAME NUMBER</code> (number is shown by /pview NAME).")
    removed = await db.remove_playlist_track(message.from_user.id, args[0], int(args[1]) - 1)
    if not removed:
        return await _reply(message, "Playlist or track number not found.")
    await _reply(message, f"✓ Removed <b>{_safe(removed.get('title'))}</b> from <b>{_safe(args[0])}</b>.")


@app.on_message(filters.command("pplay") & filters.group & ~app.bl_users)
@lang.language()
async def _playlist_play(_, message: types.Message):
    if not message.from_user:
        return
    args = _args(message)
    if not args or not valid_playlist_name(args[0]):
        return await _reply(message, "<b>Usage:</b> <code>/pplay NAME</code>")
    if not await db.get_call(message.chat.id):
        return await _reply(message, "Start voice-chat playback with <code>/play song name</code> first, then use <code>/pplay NAME</code> to add this playlist to the queue.")
    playlist = await db.get_playlist(message.from_user.id, args[0])
    if not playlist:
        return await _reply(message, "Playlist not found.")
    remaining = max(config.QUEUE_LIMIT - len(queue.get_queue(message.chat.id)), 0)
    valid_tracks = [
        item for item in playlist.get("tracks", [])
        if item.get("id") and item.get("url")
    ]
    tracks = bounded_tracks(valid_tracks, remaining)
    if not tracks:
        return await _reply(message, "The queue is full or this playlist is empty.")
    for data in tracks:
        track = document_to_track(data, Track)
        if track.id and track.url:
            track.user = message.from_user.mention
            queue.add(message.chat.id, track)
    await _reply(message, f"✓ Added <b>{len(tracks)}</b> tracks from <b>{_safe(playlist['name'])}</b> to the queue.")


@app.on_message(filters.command("pdelete") & filters.group & ~app.bl_users)
@lang.language()
async def _playlist_delete(_, message: types.Message):
    if not message.from_user:
        return
    args = _args(message)
    if not args or not valid_playlist_name(args[0]):
        return await _reply(message, "<b>Usage:</b> <code>/pdelete NAME</code>")
    deleted = await db.delete_playlist(message.from_user.id, args[0])
    await _reply(message, "✓ Playlist deleted." if deleted else "Playlist not found.")
