# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
import os
import time

from pyrogram import types

from anony import config
from anony.helpers import Media, buttons, utils
from anony.helpers._download import download_rejection, safe_file_extension
from anony.user_text import user_mention


class Telegram:
    def __init__(self):
        self.active = []
        self.events = {}
        self.last_edit = {}
        self.active_tasks = {}
        self.sleep = 5

    def get_media(self, msg: types.Message) -> bool:
        return any([msg.video, msg.audio, msg.document, msg.voice])

    async def cancel(self, query: types.CallbackQuery):
        message_id = query.message.id
        event = self.events.get(message_id)
        task = self.active_tasks.get(message_id)
        if event:
            event.set()

        if task and not task.done():
            task.cancel()
        if event or task:
            await query.edit_message_text(
                query.lang["dl_cancel"].format(user_mention(query.from_user))
            )
        else:
            await query.answer(query.lang["dl_not_found"], show_alert=True)

    async def download(self, msg: types.Message, sent: types.Message) -> Media | None:
        media = msg.audio or msg.voice or msg.video or msg.document
        if media is None:
            await sent.edit_text("No supported audio or video file was found.")
            return await sent.stop_propagation()

        duration = int(getattr(media, "duration", 0) or 0)
        file_size = int(getattr(media, "file_size", 0) or 0)
        rejection = download_rejection(
            duration, file_size, config.DURATION_LIMIT, 200 * 1024 * 1024
        )
        if rejection == "duration":
            await sent.edit_text(
                sent.lang["play_duration_limit"].format(config.DURATION_LIMIT // 60)
            )
            return await sent.stop_propagation()
        if rejection == "size":
            await sent.edit_text(sent.lang["dl_limit"])
            return await sent.stop_propagation()

        file_id = str(
            getattr(media, "file_unique_id", None)
            or getattr(media, "file_id", "")
        )
        if not file_id:
            await sent.edit_text("Telegram did not provide a usable file identifier.")
            return await sent.stop_propagation()

        file_name = getattr(media, "file_name", None)
        mime_type = getattr(media, "mime_type", None)
        file_ext = safe_file_extension(file_name, mime_type)
        file_title = getattr(media, "title", None) or file_name or "Telegram File"
        video = bool((mime_type or "").startswith("video/"))
        file_path = os.path.join("downloads", f"{file_id}.{file_ext}")
        msg_id = sent.id

        event = asyncio.Event()
        self.events[msg_id] = event
        self.last_edit[msg_id] = 0
        start_time = time.time()

        async def progress(current, total):
            if event.is_set() or total <= 0:
                return

            now = time.time()
            if now - self.last_edit.get(msg_id, 0) < self.sleep:
                return

            self.last_edit[msg_id] = now
            percent = current * 100 / total
            speed = current / max(now - start_time, 1e-6)
            eta = utils.format_eta(int((total - current) / speed)) if speed > 0 else "—"
            text = sent.lang["dl_progress"].format(
                utils.format_size(current),
                utils.format_size(total),
                percent,
                utils.format_size(speed),
                eta,
            )
            await sent.edit_text(
                text, reply_markup=buttons.cancel_dl(sent.lang["cancel"])
            )

        try:
            if not os.path.exists(file_path):
                if file_id in self.active:
                    await sent.edit_text(sent.lang["dl_active"])
                    return await sent.stop_propagation()

                self.active.append(file_id)
                task = asyncio.create_task(
                    msg.download(file_name=file_path, progress=progress)
                )
                self.active_tasks[msg_id] = task
                try:
                    await task
                    await sent.edit_text(
                        sent.lang["dl_complete"].format(
                            round(time.time() - start_time, 2)
                        )
                    )
                except BaseException:
                    # Pyrogram writes directly to the destination. Remove a
                    # partial file after cancellation or an interrupted transfer.
                    if os.path.exists(file_path):
                        try:
                            os.remove(file_path)
                        except OSError:
                            pass
                    raise
                finally:
                    self.active_tasks.pop(msg_id, None)
                    if file_id in self.active:
                        self.active.remove(file_id)

            return Media(
                id=file_id,
                duration=time.strftime("%M:%S", time.gmtime(duration)),
                duration_sec=duration,
                file_path=file_path,
                message_id=sent.id,
                url=msg.link,
                title=str(file_title)[:25],
                video=video,
            )
        except asyncio.CancelledError:
            return await sent.stop_propagation()
        finally:
            self.events.pop(msg_id, None)
            self.last_edit.pop(msg_id, None)
            task = self.active_tasks.pop(msg_id, None)
            if task and not task.done():
                task.cancel()
            if file_id in self.active:
                self.active.remove(file_id)

    async def process_m3u8(self, url: str, msg_id: int, video: bool) -> Media:
        return Media(
            id=str(msg_id),
            file_path=url,
            message_id=msg_id,
            url=url,
            title="M3U8 Stream",
            video=video,
        )
