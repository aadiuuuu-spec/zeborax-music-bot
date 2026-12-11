# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
from html import escape, unescape
import re

from ntgcalls import (ConnectionNotFound, TelegramServerError,
                      RTMPStreamingUnsupported, ConnectionError,
                      TransportParseException)
from pyrogram.errors import (ChatSendMediaForbidden, ChatSendPhotosForbidden,
                             MessageIdInvalid)
from pyrogram.types import InputMediaPhoto, InputRichMessageMedia, Message
from pytgcalls import PyTgCalls, exceptions, types
from pytgcalls.pytgcalls_session import PyTgCallsSession

from anony import (app, config, db, lang, logger,
                   queue, thumb, userbot, yt)
from anony.helpers import Media, Track, buttons

_SMALL_CAPS = str.maketrans({
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ",
    "f": "ꜰ", "g": "ɢ", "h": "ʜ", "i": "ɪ", "j": "ᴊ",
    "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ", "o": "ᴏ",
    "p": "ᴘ", "q": "ǫ", "r": "ʀ", "s": "s", "t": "ᴛ",
    "u": "ᴜ", "v": "ᴠ", "w": "ᴡ", "x": "x", "y": "ʏ", "z": "ᴢ",
})


def style_error(text: str) -> str:
    """Apply the bot's small-caps style without changing HTML tags or URLs."""
    return re.sub(
        r"(<[^>]+>)|([^<]+)",
        lambda match: match.group(1) or match.group(2).translate(_SMALL_CAPS),
        text,
    )


class TgCall(PyTgCalls):
    def __init__(self):
        self.clients = []
        self.player_thumbs = {}

    def _player_card_html(self, media, status: str | None = None, action: str | None = None) -> str:
        raw_title = str(media.title or "Unknown")
        short_title = raw_title.split("|", 1)[0].split("(", 1)[0].strip() or raw_title
        title = escape(short_title)
        url = escape(str(media.url or ""), quote=True)
        raw_user = str(media.user or "Unknown")
        raw_user = unescape(re.sub(r"<[^>]*>", "", raw_user)).strip()
        played_by = escape(raw_user or "Unknown")
        duration = escape(str(media.duration or "0:00"))
        display_status = escape(status or "PLAYING")

        total = max(int(getattr(media, "duration_sec", 0) or 0), 0)
        elapsed = max(int(getattr(media, "time", 0) or 0), 0)
        elapsed = min(elapsed, total) if total else elapsed
        width = 14
        filled = min(int((elapsed / total) * width), width) if total else 0
        progress = "━" * filled + ("●" if filled < width else "●") + "━" * max(width - filled - 1, 0)

        def clock(seconds):
            seconds = max(int(seconds or 0), 0)
            hours, remainder = divmod(seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

        progress_line = (
            f"<code>{clock(elapsed)} {progress} -{clock(max(total - elapsed, 0))}</code>"
            if total else f"<code>{clock(elapsed)} {progress} LIVE</code>"
        )
        action_line = f"<p>✦ {escape(action)}</p>" if action else ""
        return (
            "<h2>🎧 STARTED PLAYING</h2>"
            "<p>♫ ZEVORAX MUSIC • LIVE STREAM</p>"
            "<blockquote><b>🎵 TRACK</b><br>"
            f'<a href="{url}">{title}</a></blockquote>'
            "<blockquote><b>⏱ PROGRESS</b><br>"
            f"{progress_line}</blockquote>"
            "<p><b>DURATION</b> · "
            f"{duration}<br><b>STATUS</b> · {display_status}</p>"
            "<blockquote><b>👤 REQUESTER</b><br>"
            f"{played_by}</blockquote>"
            f"{action_line}"
            "<footer>Use the controls below.</footer>"
        )

    async def _render_player_card(
        self,
        message: Message,
        chat_id: int,
        media,
        content: str,
        keyboard,
        media_blocks=None,
    ):
        text_only = re.sub(
            r"<figure>.*?</figure>",
            "",
            content,
            flags=re.DOTALL,
        )
        try:
            return await buttons.rich_edit(
                message,
                content,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=True,
                media=media_blocks,
            )
        except (ChatSendMediaForbidden, ChatSendPhotosForbidden):
            # Keep a single player message; never post artwork as a second message.
            return await buttons.rich_edit(
                message,
                text_only,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=True,
            )
        except MessageIdInvalid:
            return await self._send_player_fallback(
                message, chat_id, media, content, media_blocks, keyboard
            )
        except Exception as exc:
            logger.warning(
                f"Rich player card failed in {chat_id}; retrying as one Rich Message: {exc}"
            )
            return await self._send_player_fallback(
                message, chat_id, media, content, media_blocks, keyboard
            )

    async def _send_player_fallback(
        self, message: Message, chat_id: int, media, content: str,
        media_blocks, keyboard
    ):
        """Resend the player as one Rich Message; text-only if media is rejected."""
        try:
            sent = await buttons.rich_send(
                chat_id=chat_id,
                text=content,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=True,
                media=media_blocks,
            )
        except Exception as exc:
            logger.warning(
                f"Rich player resend failed in {chat_id}; sending text-only card: {exc}"
            )
            text_only = re.sub(
                r"<figure>.*?</figure>",
                "",
                content,
                flags=re.DOTALL,
            )
            sent = await buttons.rich_send(
                chat_id=chat_id,
                text=text_only,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=True,
            )
        if media:
            media.message_id = sent.id
        try:
            await message.delete()
        except Exception:
            pass
        return sent

    async def update_player_card(
        self,
        message: Message,
        chat_id: int,
        status: str | None = None,
        action: str | None = None,
    ):
        media = queue.get_current(chat_id)
        if not media:
            return
        thumb_file = self.player_thumbs.get(chat_id)
        media_blocks = None
        image = ""
        if thumb_file:
            try:
                media_blocks = [
                    InputRichMessageMedia(
                        id="player_cover",
                        media=InputMediaPhoto(media=thumb_file),
                    )
                ]
                image = (
                    '<figure><img src="tg://photo?id=player_cover"/>'
                    '<figcaption>♫ ZEVORAX MUSIC • NOW PLAYING</figcaption></figure>'
                )
            except Exception as exc:
                logger.warning(f"Could not prepare player artwork in {chat_id}: {exc}")
        content = (
            "<blockquote expandable>"
            + image
            + self._player_card_html(media, status, action)
            + "</blockquote>"
        )
        return await self._render_player_card(
            message,
            chat_id,
            media,
            content,
            buttons.controls(chat_id),
            media_blocks,
        )

    async def pause(self, chat_id: int) -> bool:
        client = await db.get_assistant(chat_id)
        await db.playing(chat_id, paused=True)
        try:
            return await client.pause(chat_id)
        except (ConnectionNotFound, exceptions.NotInCallError):
            await self.stop(chat_id)

    async def resume(self, chat_id: int) -> bool:
        client = await db.get_assistant(chat_id)
        await db.playing(chat_id, paused=False)
        try:
            return await client.resume(chat_id)
        except (ConnectionNotFound, exceptions.NotInCallError):
            await self.stop(chat_id)

    async def stop(self, chat_id: int) -> None:
        client = await db.get_assistant(chat_id)
        queue.clear(chat_id)
        await db.remove_call(chat_id)
        await db.set_loop(chat_id, 0)

        self.player_thumbs.pop(chat_id, None)
        try:
            await client.leave_call(chat_id, close=False)
        except Exception:
            pass


    async def play_media(
        self,
        chat_id: int,
        message: Message,
        media: Media | Track,
        seek_time: int = 0,
    ) -> None:
        client = await db.get_assistant(chat_id)
        _lang = await lang.get_lang(chat_id)
        _thumb = (
            await thumb.generate(media)
            if isinstance(media, Track)
            else config.DEFAULT_THUMB
        ) if config.THUMB_GEN else None

        if not media.file_path:
            await message.edit_text(style_error(_lang["error_no_file"].format(config.SUPPORT_CHAT)))
            return await self.play_next(chat_id)

        stream = types.MediaStream(
            media_path=media.file_path,
            audio_parameters=types.AudioQuality.HIGH,
            video_parameters=types.VideoQuality.HD_720p,
            audio_flags=types.MediaStream.Flags.REQUIRED,
            video_flags=(
                types.MediaStream.Flags.AUTO_DETECT
                if media.video
                else types.MediaStream.Flags.IGNORE
            ),
            ffmpeg_parameters=f"-ss {seek_time}" if seek_time > 1 else None,
        )
        try:
            await client.play(
                chat_id=chat_id,
                stream=stream,
                config=types.GroupCallConfig(auto_start=False),
            )
            if not seek_time:
                media.time = 1
                await db.add_call(chat_id)
                self.player_thumbs[chat_id] = _thumb
                image = ""
                media_blocks = None
                if _thumb:
                    try:
                        media_blocks = [
                            InputRichMessageMedia(
                                id="player_cover",
                                media=InputMediaPhoto(media=_thumb),
                            )
                        ]
                        image = (
                            '<figure><img src="tg://photo?id=player_cover"/>'
                            '<figcaption>♫ ZEVORAX MUSIC • NOW PLAYING</figcaption></figure>'
                        )
                    except Exception as exc:
                        logger.warning(
                            f"Could not prepare player artwork in {chat_id}: {exc}"
                        )
                player_text = (
                    "<blockquote expandable>"
                    + image
                    + self._player_card_html(media)
                    + "</blockquote>"
                )
                await self._render_player_card(
                    message,
                    chat_id,
                    media,
                    player_text,
                    buttons.controls(chat_id),
                    media_blocks,
                )
        except FileNotFoundError:
            await message.edit_text(style_error(_lang["error_no_file"].format(config.SUPPORT_CHAT)))
            await self.play_next(chat_id)
        except exceptions.NoActiveGroupCall:
            await self.stop(chat_id)
            await message.edit_text(style_error(_lang["error_no_call"]))
        except exceptions.NoAudioSourceFound:
            await message.edit_text(style_error(_lang["error_no_audio"]))
            await self.play_next(chat_id)
        except (ConnectionError, ConnectionNotFound, TelegramServerError,
                TransportParseException, TimeoutError):
            await self.stop(chat_id)
            await message.edit_text(style_error(_lang["error_tg_server"]))
        except RTMPStreamingUnsupported:
            await self.stop(chat_id)
            await message.edit_text(style_error(_lang["error_rtmp"]))


    async def replay(self, chat_id: int) -> None:
        if not await db.get_call(chat_id):
            return

        media = queue.get_current(chat_id)
        _lang = await lang.get_lang(chat_id)
        msg = await app.send_message(chat_id=chat_id, text=_lang["play_again"])
        media.message_id = msg.id
        await self.play_media(chat_id, msg, media)


    async def play_next(self, chat_id: int) -> None:
        if loop := await db.get_loop(chat_id):
            await db.set_loop(chat_id, loop - 1)
            return await self.replay(chat_id)

        previous = queue.get_current(chat_id)
        if previous:
            queue.remember_played(chat_id, previous.id)
        media = queue.get_next(chat_id)

        # Always play user-requested queue items first. Generate an autoplay
        # recommendation only when the user queue is empty.
        if previous and media is None and await db.get_autoplay(chat_id):
            title = str(previous.title or "").strip()
            queued_ids = {item.id for item in queue.get_queue(chat_id)}
            excluded_ids = queued_ids | queue.recent_ids(chat_id) | {previous.id}
            related = None
            if title:
                try:
                    # Autoplay is best-effort: never let recommendation lookup
                    # hold the voice chat without a next track for too long.
                    related = await asyncio.wait_for(
                        yt.search_related(
                            title,
                            channel=getattr(previous, "channel_name", None) or "",
                            exclude_ids=excluded_ids,
                            video=previous.video,
                            max_duration=config.DURATION_LIMIT,
                            current_id=previous.id,
                        ),
                        timeout=7,
                    )
                except asyncio.TimeoutError:
                    logger.warning(
                        f"Autoplay lookup timed out for {title!r} in chat {chat_id}"
                    )
            if related:
                related.user = "AutoPlay"
                queue.add(chat_id, related)
                logger.info(
                    f"Autoplay selected related track {related.title!r} "
                    f"({related.id}) for chat {chat_id}"
                )
                if media is None:
                    media = related
            else:
                logger.warning(
                    f"Autoplay found no eligible related track for "
                    f"{title!r} in chat {chat_id}"
                )

        # The queue can be empty when autoplay is disabled or when no
        # related track is found. Check before reading media.message_id.
        if media is None:
            return await self.stop(chat_id)

        try:
            if media.message_id:
                await app.delete_messages(
                    chat_id=chat_id,
                    message_ids=media.message_id,
                    revoke=True,
                )
                media.message_id = 0
        except Exception:
            pass

        _lang = await lang.get_lang(chat_id)
        msg = await app.send_message(chat_id=chat_id, text=_lang["play_next"])
        if not media.file_path:
            media.file_path = await yt.download(media.id, video=media.video)
            if not media.file_path:
                await self.play_next(chat_id)
                return await msg.edit_text(
                    style_error(_lang["error_no_file"].format(config.SUPPORT_CHAT))
                )

        media.message_id = msg.id
        await self.play_media(chat_id, msg, media)


    async def ping(self) -> float:
        pings = [client.ping for client in self.clients]
        return round(sum(pings) / len(pings), 2)


    async def decorators(self, client: PyTgCalls) -> None:
        @client.on_update()
        async def update_handler(_, update: types.Update) -> None:
            if isinstance(update, types.StreamEnded):
                if update.stream_type == types.StreamEnded.Type.AUDIO:
                    await self.play_next(update.chat_id)
            elif isinstance(update, types.ChatUpdate):
                if update.status in [
                    types.ChatUpdate.Status.KICKED,
                    types.ChatUpdate.Status.LEFT_GROUP,
                    types.ChatUpdate.Status.CLOSED_VOICE_CHAT,
                ]:
                    await self.stop(update.chat_id)


    async def boot(self) -> None:
        PyTgCallsSession.notice_displayed = True
        for ub in userbot.clients:
            client = PyTgCalls(ub)
            await client.start()
            self.clients.append(client)
            await self.decorators(client)
        logger.info("PyTgCalls client(s) started.")
