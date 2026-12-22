# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio

from pyrogram import enums, errors, types

from anony import app, config, db, logger, queue, yt
from anony.helpers import buttons, utils
from anony.user_text import user_mention


async def _join_assistant(m: types.Message, chat_id: int) -> bool:
    """Join the group's voice-chat assistant while track lookup/download runs."""
    client = await db.get_client(chat_id)
    try:
        member = await app.get_chat_member(chat_id, client.id)
        if member.status in [
            enums.ChatMemberStatus.BANNED,
            enums.ChatMemberStatus.RESTRICTED,
        ]:
            try:
                await app.unban_chat_member(chat_id=chat_id, user_id=client.id)
            except Exception:
                await buttons.rich_reply(
                    m,
                    m.lang["play_banned"].format(
                        app.name,
                        client.id,
                        user_mention(client),
                        f"@{client.username}" if client.username else None,
                    ),
                )
                return False
    except errors.ChatAdminRequired:
        await buttons.rich_reply(m, m.lang["admin_required"])
        return False
    except errors.UserNotParticipant:
        if m.chat.username:
            invite_link = m.chat.username
        else:
            try:
                invite_link = (await app.get_chat(chat_id)).invite_link
                if not invite_link:
                    invite_link = await app.export_chat_invite_link(chat_id)
            except errors.ChatAdminRequired:
                await buttons.rich_reply(m, m.lang["admin_required"])
                return False
            except Exception as ex:
                await buttons.rich_reply(
                    m, m.lang["play_invite_error"].format(type(ex).__name__)
                )
                return False

        notice = await buttons.rich_reply(
            m, m.lang["play_invite"].format(app.name)
        )
        try:
            await client.join_chat(invite_link)
        except errors.UserAlreadyParticipant:
            pass
        except errors.InviteRequestSent:
            await asyncio.sleep(2)
            try:
                await app.approve_chat_join_request(chat_id, client.id)
            except errors.HideRequesterMissing:
                pass
            except Exception as ex:
                await notice.edit_text(
                    m.lang["play_invite_error"].format(type(ex).__name__)
                )
                return False
        except Exception as ex:
            logger.error(f"Error joining chat - {chat_id}: {ex}")
            await notice.edit_text(
                m.lang["play_invite_error"].format(type(ex).__name__)
            )
            return False

        try:
            await notice.delete()
        except Exception:
            pass

    return True


def checkUB(play):
    async def wrapper(_, m: types.Message):
        channel_post = (
            m.chat.type == enums.ChatType.CHANNEL
            and m.sender_chat is not None
            and m.sender_chat.id == m.chat.id
        )
        if not m.from_user and not channel_post:
            return await buttons.rich_reply(m, m.lang["play_user_invalid"])

        chat_id = m.chat.id
        if m.chat.type not in (enums.ChatType.SUPERGROUP, enums.ChatType.CHANNEL):
            return await buttons.rich_reply(m, m.lang["play_chat_invalid"])
        if channel_post:
            try:
                bot_member = await app.get_chat_member(chat_id, app.id)
                if (
                    bot_member.status not in (
                        enums.ChatMemberStatus.ADMINISTRATOR,
                        enums.ChatMemberStatus.OWNER,
                    )
                    or not getattr(bot_member, "privileges", None)
                    or not bot_member.privileges.can_manage_video_chats
                ):
                    return await buttons.rich_reply(
                        m, "Make ZevoraX an admin with Manage Video Chats permission in this channel."
                    )
            except Exception as exc:
                return await buttons.rich_reply(
                    m, f"Could not verify channel permissions: <code>{type(exc).__name__}</code>"
                )

        if not m.reply_to_message and (
            len(m.command) < 2 or (len(m.command) == 2 and m.command[1] == "-f")
        ):
            return await buttons.rich_reply(m, m.lang["play_usage"])

        if len(queue.get_queue(chat_id)) >= config.QUEUE_LIMIT:
            return await buttons.rich_reply(
                m, m.lang["play_queue_full"].format(config.QUEUE_LIMIT)
            )

        force = m.command[0].endswith("force") or (
            len(m.command) > 1 and "-f" in m.command[1]
        )
        command_name = m.command[0].lstrip("c")
        video = command_name.startswith("v") and config.VIDEO_PLAY
        url = utils.get_url(m)
        if url and yt.invalid(url):
            return await buttons.rich_reply(
                m, m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )
        m3u8 = url and yt.is_stream_url(url)

        play_mode = await db.get_play_mode(chat_id)
        if (play_mode or force) and m.from_user:
            adminlist = await db.get_admins(chat_id)
            if (
                m.from_user.id not in adminlist
                and not await db.is_auth(chat_id, m.from_user.id)
                and m.from_user.id not in app.sudoers
            ):
                return await buttons.rich_reply(m, m.lang["play_admin"])

        # Start the assistant membership check/join immediately, but do not
        # block YouTube search and download on it. play_hndlr awaits this task
        # only when the media is ready to enter the voice chat.
        join_task = None
        if chat_id not in db.active_calls:
            join_task = asyncio.create_task(_join_assistant(m, chat_id))
            # Retrieve failures even when the track is only queued and the
            # handler returns without needing to await the join task.
            join_task.add_done_callback(
                lambda task: task.exception() if not task.cancelled() else None
            )

        if await db.get_cmd_delete(chat_id):
            try:
                await m.delete()
            except Exception:
                pass

        return await play(_, m, force, m3u8, video, url, join_task)

    return wrapper
