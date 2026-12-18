"""Pure helpers for personal music playlists.

Kept independent of Telegram and MongoDB so the data rules can be unit-tested.
"""
import re

_PLAYLIST_NAME = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


def valid_playlist_name(name: str) -> bool:
    return bool(_PLAYLIST_NAME.fullmatch(str(name or "")))


def track_to_document(track) -> dict:
    return {
        "id": str(getattr(track, "id", "") or ""),
        "title": str(getattr(track, "title", None) or "Unknown track"),
        "url": str(getattr(track, "url", None) or ""),
        "duration": str(getattr(track, "duration", None) or "00:00"),
        "duration_sec": max(int(getattr(track, "duration_sec", 0) or 0), 0),
        "thumbnail": str(getattr(track, "thumbnail", None) or ""),
        "video": bool(getattr(track, "video", False)),
    }


def document_to_track(document, track_type):
    data = dict(document or {})
    return track_type(
        id=str(data.get("id") or ""),
        title=str(data.get("title") or "Unknown track"),
        url=str(data.get("url") or ""),
        duration=str(data.get("duration") or "00:00"),
        duration_sec=max(int(data.get("duration_sec", 0) or 0), 0),
        thumbnail=str(data.get("thumbnail") or "") or None,
        video=bool(data.get("video", False)),
    )


def bounded_tracks(tracks, remaining: int) -> list:
    return list(tracks or [])[:max(int(remaining), 0)]
