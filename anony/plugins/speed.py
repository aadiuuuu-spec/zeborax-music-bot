"""Admin-controlled audio playback speed with cached FFmpeg variants."""

import asyncio
import html
import os
from pathlib import Path

from pyrogram import filters, types

from anony import anon, app, db, queue
from anony.helpers import buttons


_BUSY: set[int] = set()


def _duration(seconds: int) -> str:
    minutes, remainder = divmod(max(int(seconds), 0), 60)
    return f"{minutes}:{remainder:02d}"


@app.on_message(filters.command(["speed"]) & filters.group & ~app.bl_users)
async def set_playback_speed(_, message: types.Message):
    if not message.from_user:
        return
    chat_id = message.chat.id
    admins = await db.get_admins(chat_id)
    if (
        message.from_user.id not in admins
        and message.from_user.id not in app.sudoers
        and not await db.is_auth(chat_id, message.from_user.id)
    ):
        return await buttons.rich_reply(message, "Only group admins and authorized users can change playback speed.")

    if len(message.command) < 2:
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> <code>/speed 0.75</code> to <code>/speed 1.50</code>\n"
            "Use <code>/speed 1.0</code> to restore normal speed. "
            "The current track restarts from the beginning.",
            expandable=False,
        )

    try:
        speed = round(float(message.command[1]), 2)
    except (TypeError, ValueError):
        return await buttons.rich_reply(message, "Speed must be a number between 0.75 and 1.50.")
    if not 0.75 <= speed <= 1.50:
        return await buttons.rich_reply(message, "Supported speed range is 0.75× to 1.50×.")

    if not await db.get_call(chat_id):
        return await buttons.rich_reply(message, "No track is currently playing.")
    if chat_id in _BUSY:
        return await buttons.rich_reply(message, "A speed change is already running in this group.")

    media = queue.get_current(chat_id)
    if not media or not media.file_path or int(getattr(media, "duration_sec", 0) or 0) <= 0:
        return await buttons.rich_reply(message, "Speed control is available for downloaded, non-live tracks only.")
    if getattr(media, "video", False):
        return await buttons.rich_reply(message, "Speed control currently supports audio playback only.")

    _BUSY.add(chat_id)
    status = await buttons.rich_reply(message, "Preparing the new playback speed…")
    old_path = media.file_path
    old_message_id = media.message_id
    old_duration = media.duration_sec
    original_path = getattr(media, "original_file_path", old_path)
    original_duration = int(getattr(media, "original_duration_sec", old_duration) or old_duration)

    try:
        if speed == 1.0:
            output_path = original_path
        else:
            safe_speed = f"{speed:.2f}".replace(".", "_")
            output_path = f"downloads/{media.id}_speed_{safe_speed}.ogg"
            if not Path(output_path).is_file():
                process = await asyncio.create_subprocess_exec(
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", original_path,
                    "-filter:a", f"atempo={speed:.2f}",
                    "-vn", "-c:a", "libopus", "-b:a", "128k",
                    output_path,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    _, stderr = await asyncio.wait_for(process.communicate(), timeout=90)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.communicate()
                    raise RuntimeError("FFmpeg timed out while preparing the audio.")
                if process.returncode != 0 or not Path(output_path).is_file():
                    detail = (stderr or b"").decode("utf-8", "replace")[-500:]
                    raise RuntimeError(detail or "FFmpeg could not create the audio variant.")

        media.original_file_path = original_path
        media.original_duration_sec = original_duration
        media.file_path = output_path
        media.duration_sec = round(original_duration / speed)
        media.duration = _duration(media.duration_sec)
        media.time = 0

        player_message = await app.send_message(
            chat_id,
            f"Applying playback speed {speed:.2f}×…",
        )
        media.message_id = player_message.id
        try:
            await anon.play_media(chat_id, player_message, media, backup=False)
        except Exception:
            media.file_path = old_path
            media.duration_sec = old_duration
            media.message_id = old_message_id
            try:
                await player_message.delete()
            except Exception:
                pass
            raise

        if old_message_id and old_message_id != player_message.id:
            try:
                await app.delete_messages(chat_id, old_message_id)
            except Exception:
                pass
        try:
            await status.delete()
        except Exception:
            pass
    except Exception as error:
        media.file_path = old_path
        media.duration_sec = old_duration
        media.message_id = old_message_id
        await buttons.rich_edit(
            status,
            "Could not change playback speed. The previous stream was kept.\n"
            f"<code>{html.escape(type(error).__name__)}</code>",
            expandable=False,
        )
    finally:
        _BUSY.discard(chat_id)
