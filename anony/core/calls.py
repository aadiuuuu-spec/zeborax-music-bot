# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
from html import escape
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
from anony.helpers._text import clean_requester, clean_track_title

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
        self.thumb_tasks = {}
        self.backup_tasks = set()
        # Telegram document uploads can consume substantial memory. Serialize
        # backups and cap queued tasks so a slow storage channel cannot grow
        # an unbounded in-memory backlog.
        self.backup_semaphore = asyncio.Semaphore(1)
        self.max_backup_tasks = 4

    def _player_card_html(
        self,
        media,
        status: str | None = None,
        action: str | None = None,
        playing: bool = True,
    ) -> str:
        title = escape(clean_track_title(media.title))
        url = escape(str(media.url or ""), quote=True)
        played_by = escape(clean_requester(media.user))

        total = max(int(getattr(media, "duration_sec", 0) or 0), 0)
        elapsed = max(int(getattr(media, "time", 0) or 0), 0)
        elapsed = min(elapsed, total) if total else elapsed
        def clock(seconds):
            seconds = max(int(seconds or 0), 0)
            hours, remainder = divmod(seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

        duration = clock(total) if total else "LIVE"
        # `action` is built from trusted locale markup plus an HTML-safe user mention.
        # Preserve its formatting instead of escaping the tags into visible text.
        player_state = "▶ Nᴏᴡ Pʟᴀʏɪɴɢ" if playing else "Ⅱ Pᴀᴜsᴇᴅ"
        status_line = f"<p>✦ {escape(status)}</p>" if status else ""
        action_line = f"<p>✦ {action}</p>" if action else ""
        return (
            f"<blockquote>{player_state} ┊ {escape(duration)}</blockquote>"
            "<blockquote>"
            f'🎼 𝖳ɪᴛʟᴇ : <a href="{url}">{title}</a><br>'
            f"👤 𝖯ʟᴀʏᴇᴅ 𝖡ʏ : {played_by}"
            "</blockquote>"
            f"{status_line}{action_line}"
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
        text_only = re.sub(r"<img\b[^>]*?/?>", "", content, flags=re.IGNORECASE)
        try:
            return await buttons.rich_edit(
                message,
                content,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=False,
                media=media_blocks,
                fallback=False,
            )
        except (ChatSendMediaForbidden, ChatSendPhotosForbidden):
            # Keep a single player message; never post artwork as a second message.
            return await buttons.rich_edit(
                message,
                text_only,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=False,
                fallback=False,
            )
        except MessageIdInvalid:
            return await self._send_player_fallback(
                message, chat_id, media, content, media_blocks, keyboard
            )
        except Exception as exc:
            logger.exception(f"Player Rich Message edit failed in {chat_id}: {exc}")
            if media_blocks:
                return await buttons.rich_edit(
                    message,
                    text_only,
                    reply_markup=keyboard,
                    expandable=False,
                    native_buttons=False,
                    fallback=False,
                )
            raise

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
                native_buttons=False,
                media=media_blocks,
                fallback=False,
            )
        except (ChatSendMediaForbidden, ChatSendPhotosForbidden):
            text_only = re.sub(r"<img\b[^>]*?/?>", "", content, flags=re.IGNORECASE)
            sent = await buttons.rich_send(
                chat_id=chat_id,
                text=text_only,
                reply_markup=keyboard,
                expandable=False,
                native_buttons=False,
                fallback=False,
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
        playing: bool = True,
        style_tick: int = 0,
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
                    '<img src="tg://photo?id=player_cover"/>'
                )
            except Exception as exc:
                logger.warning(f"Could not prepare player artwork in {chat_id}: {exc}")
        content = (
            image
            + self._player_card_html(media, status, action, playing)
        )
        autoplay_enabled = await db.get_autoplay(chat_id)
        return await self._render_player_card(
            message,
            chat_id,
            media,
            content,
            buttons.controls(
                chat_id,
                playing=playing,
                autoplay=autoplay_enabled,
                elapsed=media.time,
                total=media.duration_sec,
                style_tick=style_tick,
            ),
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
        thumb_task = self.thumb_tasks.pop(chat_id, None)
        if thumb_task and not thumb_task.done():
            thumb_task.cancel()
        try:
            await client.leave_call(chat_id, close=False)
        except Exception:
            pass


    async def _attach_player_thumb(
        self, message: Message, chat_id: int, media: Track
    ) -> None:
        """Generate artwork after audio has started; never delay voice playback."""
        try:
            thumb_file = await thumb.generate(media)
            current = queue.get_current(chat_id)
            if not thumb_file or not current or current.id != media.id:
                return
            self.player_thumbs[chat_id] = thumb_file
            await self.update_player_card(message, chat_id)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(f"Deferred player artwork failed in {chat_id}: {exc}")

    async def _backup_played_media(self, media, chat_id: int) -> None:
        """Archive each successfully started media item without blocking playback."""
        if (
            not config.STORAGE_CHANNEL
            or not media.file_path
            or int(getattr(media, "duration_sec", 0) or 0) <= 0
        ):
            return

        title = escape(str(media.title or "Unknown media"))
        source = escape(str(media.url or ""))
        requester = escape(clean_requester(media.user))
        media_type = "Video" if media.video else "Audio"
        caption = (
            f"<b>🎵 {media_type} Backup</b>\n"
            f"<b>Title:</b> {title}\n"
            f"<b>Requested by:</b> {requester}\n"
            f"<b>Source chat:</b> <code>{chat_id}</code>\n"
            f"<b>Duration:</b> {escape(str(media.duration or 'Unknown'))}\n"
            f"<b>Source:</b> {source or 'Unavailable'}"
        )
        try:
            async with self.backup_semaphore:
                await app.send_document(
                    chat_id=config.STORAGE_CHANNEL,
                    document=media.file_path,
                    caption=caption,
                )
            logger.info(
                "MEDIA_BACKUP_OK chat=%s media_id=%s type=%s",
                chat_id, media.id, media_type,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                "MEDIA_BACKUP_FAILED chat=%s media_id=%s: %s",
                chat_id, media.id, exc,
            )

    def _schedule_media_backup(self, media, chat_id: int) -> None:
        if not config.STORAGE_CHANNEL or not media.file_path:
            return
        if len(self.backup_tasks) >= self.max_backup_tasks:
            logger.warning(
                "MEDIA_BACKUP_SKIPPED backlog_limit=%s chat=%s media_id=%s",
                self.max_backup_tasks, chat_id, media.id,
            )
            return
        task = asyncio.create_task(self._backup_played_media(media, chat_id))
        self.backup_tasks.add(task)
        task.add_done_callback(self.backup_tasks.discard)

    async def play_media(
        self,
        chat_id: int,
        message: Message,
        media: Media | Track,
        seek_time: int = 0,
        backup: bool = True,
        advance_attempt: int = 0,
    ) -> None:
        client = await db.get_assistant(chat_id)
        _lang = await lang.get_lang(chat_id)
        # Telegram media uses the configured static cover. YouTube artwork is
        # generated asynchronously after the stream is already running.
        _thumb = (
            config.DEFAULT_THUMB if not isinstance(media, Track) else None
        ) if config.THUMB_GEN else None

        if not media.file_path:
            await message.edit_text(style_error(_lang["error_no_file"].format(config.SUPPORT_CHAT)))
            return await self.play_next(chat_id, _attempt=advance_attempt + 1)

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
                if backup:
                    self._schedule_media_backup(media, chat_id)
                media.time = 1
                await db.add_call(chat_id)
                self.player_thumbs.pop(chat_id, None)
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
                            '<img src="tg://photo?id=player_cover"/>'
                        )
                    except Exception as exc:
                        logger.warning(
                            f"Could not prepare player artwork in {chat_id}: {exc}"
                        )
                player_text = (
                    image
                    + self._player_card_html(media)
                )
                player_message = await self._render_player_card(
                    message,
                    chat_id,
                    media,
                    player_text,
                    buttons.controls(
                        chat_id,
                        elapsed=media.time,
                        total=media.duration_sec,
                    ),
                    media_blocks,
                )
                if isinstance(media, Track) and config.THUMB_GEN:
                    old_task = self.thumb_tasks.pop(chat_id, None)
                    if old_task and not old_task.done():
                        old_task.cancel()
                    self.thumb_tasks[chat_id] = asyncio.create_task(
                        self._attach_player_thumb(player_message or message, chat_id, media)
                    )
        except FileNotFoundError:
            await message.edit_text(style_error(_lang["error_no_file"].format(config.SUPPORT_CHAT)))
            await self.play_next(chat_id, _attempt=advance_attempt + 1)
        except exceptions.NoActiveGroupCall:
            await self.stop(chat_id)
            await message.edit_text(style_error(_lang["error_no_call"]))
        except exceptions.NoAudioSourceFound:
            await message.edit_text(style_error(_lang["error_no_audio"]))
            await self.play_next(chat_id, _attempt=advance_attempt + 1)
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


    async def play_next(self, chat_id: int, _attempt: int = 0) -> None:
        # A malformed/deleted item must not create unbounded recursive retries.
        if _attempt >= 20:
            logger.error(
                "Playback stopped after %s consecutive failed tracks in chat %s",
                _attempt, chat_id,
            )
            await self.stop(chat_id)
            try:
                await app.send_message(
                    chat_id=chat_id,
                    text="Playback stopped: too many consecutive tracks failed to load.",
                )
            except Exception:
                pass
            return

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
                await msg.edit_text(
                    style_error(_lang["error_no_file"].format(config.SUPPORT_CHAT))
                )
                return await self.play_next(chat_id, _attempt=_attempt + 1)

        media.message_id = msg.id
        await self.play_media(
            chat_id, msg, media, advance_attempt=_attempt
        )


    async def ping(self) -> float:
        pings = [client.ping for client in self.clients]
        return round(sum(pings) / len(pings), 2) if pings else 0.0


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
        try:
            for ub in userbot.clients:
                client = PyTgCalls(ub)
                await client.start()
                self.clients.append(client)
                await self.decorators(client)
        except BaseException:
            await self.exit()
            raise
        logger.info("PyTgCalls client(s) started.")

    async def exit(self) -> None:
        """Cancel player-side tasks and stop every started PyTgCalls client."""
        tasks = list(self.thumb_tasks.values()) + list(self.backup_tasks)
        self.thumb_tasks.clear()
        self.backup_tasks.clear()
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        clients, self.clients = self.clients, []
        for client in reversed(clients):
            try:
                await client.stop()
            except Exception:
                logger.exception("Failed to stop a PyTgCalls client cleanly.")
        self.player_thumbs.clear()
        logger.info("PyTgCalls clients stopped.")

