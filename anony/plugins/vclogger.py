# Copyright (c) 2026 ZeboraX contributors.
# Voice-chat event logging adapted from Vanshika Music's vclogger.py.
# Reference: https://github.com/Mysteriousbots/VANSHIKA_MUSIC
# Custom-emoji IDs are Telegram assets; the bot owner must be eligible to use them.

import asyncio
import inspect
from html import escape

from pyrogram import enums, filters, types

from anony import app, config, db, logger, tasks, userbot


# Telegram custom emoji IDs used by the reference design.
EMOJI_VC = "5933749305155260825"
EMOJI_LEAVE = "5407085262675138025"
EMOJI_JOIN = "5219943216781995020"
EMOJI_ADMIN = "5219899949281453881"

# Match Vanshika's compatibility guard: older Pyrogram builds do not accept
# icon_custom_emoji_id, and passing it would abort the entire log send.
_HAS_ICON = (
    "icon_custom_emoji_id"
    in inspect.signature(types.InlineKeyboardButton.__init__).parameters
)


def _button(text: str, emoji_id: str | None = None, **kwargs):
    if _HAS_ICON and emoji_id:
        kwargs["icon_custom_emoji_id"] = str(emoji_id)
    return types.InlineKeyboardButton(text=text, **kwargs)


async def _enabled(chat_id: int) -> bool:
    doc = await db.cache.find_one({"_id": f"vclog_{int(chat_id)}"})
    return bool(doc.get("enabled", False)) if doc else False


async def _set_enabled(chat_id: int, enabled: bool) -> None:
    await db.cache.update_one(
        {"_id": f"vclog_{int(chat_id)}"},
        {"$set": {"enabled": bool(enabled)}},
        upsert=True,
    )


async def _is_admin(client, chat_id: int, user_id: int) -> bool:
    try:
        member = await client.get_chat_member(chat_id, user_id)
        return member.status in (
            enums.ChatMemberStatus.OWNER,
            enums.ChatMemberStatus.ADMINISTRATOR,
        )
    except Exception:
        return False


def _mention(user) -> str:
    if not user:
        return "Unknown"
    return user.mention


def _user_link(user_id: int, user=None) -> str:
    if user:
        return user.mention
    return f'<a href="tg://user?id={int(user_id)}">Telegram user</a>'


_CHAT_LINK_CACHE = {}


async def _vc_button(chat_id: int):
    url = _CHAT_LINK_CACHE.get(chat_id)
    if not url:
        chat = await app.get_chat(chat_id)
        if getattr(chat, "username", None):
            url = f"https://t.me/{chat.username}?videochat"
        else:
            clean_id = str(chat_id)
            clean_id = clean_id[4:] if clean_id.startswith("-100") else clean_id.lstrip("-")
            url = f"https://t.me/c/{clean_id}?videochat"
        if len(_CHAT_LINK_CACHE) > 300:
            _CHAT_LINK_CACHE.clear()
        _CHAT_LINK_CACHE[chat_id] = url

    return types.InlineKeyboardMarkup(
        [[_button(
            text="JOIN VC",
            emoji_id=EMOJI_VC,
            url=url,
            style=enums.ButtonStyle.SUCCESS,
        )]]
    )

async def _send_log(chat_id: int, text: str, with_button: bool = False):
    if not await _enabled(chat_id):
        return
    try:
        markup = await _vc_button(chat_id) if with_button else None
        chat = await app.get_chat(chat_id)
        heading = escape(chat.title or str(chat_id))
        await app.send_message(
            config.LOGGER_ID,
            f"<blockquote><b>{heading}</b> · <code>{chat_id}</code></blockquote>\n{text}",
            reply_markup=markup,
        )
    except Exception:
        # Keep playback alive, but expose the actual logger failure in Railway logs.
        logger.exception("VC logger failed to send a log for chat %s", chat_id)
        return


@app.on_message(filters.command(["vclogger", "vclog"]) & filters.group & ~app.bl_users)
async def vclogger_command(client, message: types.Message):
    if not message.from_user or not await _is_admin(
        client, message.chat.id, message.from_user.id
    ):
        return await message.reply_text("Only group admins can change VC logger settings.")

    if len(message.command) != 2 or message.command[1].lower() not in ("on", "off"):
        return await message.reply_text(
            f"Usage:\n/vclogger@{app.username} on\n/vclogger@{app.username} off"
        )

    enabled = message.command[1].lower() == "on"
    await _set_enabled(message.chat.id, enabled)
    state = "ENABLED" if enabled else "DISABLED"
    emoji_id = EMOJI_ADMIN if enabled else EMOJI_LEAVE
    await message.reply_text(
        f'<blockquote><tg-emoji emoji-id="{emoji_id}">⚙️</tg-emoji> '
        f"<b>VOICE CHAT LOGGER {state}</b>\\n"
        "Sends join and leave alerts to the configured log group.</blockquote>"
    )


@app.on_message(filters.video_chat_started & filters.group)
async def vc_started_handler(_, message: types.Message):
    await _send_log(
        message.chat.id,
        f'<tg-emoji emoji-id="{EMOJI_VC}">🎧</tg-emoji> <b>VOICE CHAT STARTED</b>',
        with_button=True,
    )


@app.on_message(filters.video_chat_ended & filters.group)
async def vc_ended_handler(_, message: types.Message):
    await _send_log(
        message.chat.id,
        f'<tg-emoji emoji-id="{EMOJI_LEAVE}">🌙</tg-emoji> <b>VOICE CHAT ENDED</b>',
    )


@app.on_message(filters.video_chat_members_invited & filters.group)
async def vc_invited_handler(_, message: types.Message):
    if not message.video_chat_members_invited:
        return
    users = message.video_chat_members_invited.users or []
    if not users:
        return
    invited = ", ".join(_mention(user) for user in users[:10])
    await _send_log(
        message.chat.id,
        f'<tg-emoji emoji-id="{EMOJI_VC}">🎧</tg-emoji> '
        f"<b>VOICE CHAT INVITATION</b>\n"
        f"<b>Invited by:</b> {_mention(message.from_user)}\n"
        f"<b>Users:</b> {invited}",
        with_button=True,
    )


@app.on_chat_member_updated()
async def member_activity_logger(_, update: types.ChatMemberUpdated):
    chat_id = update.chat.id
    if not await _enabled(chat_id):
        return

    old = update.old_chat_member
    new = update.new_chat_member
    if not old or not new:
        return

    old_status = old.status
    new_status = new.status
    old_privileges = getattr(old, "privileges", None)
    new_privileges = getattr(new, "privileges", None)
    privileges_changed = old_privileges != new_privileges
    if old_status == new_status and not privileges_changed:
        return

    subject = new.user or old.user
    actor = update.from_user
    if old_status == new_status and privileges_changed:
        action = "ADMIN PRIVILEGES UPDATED"
    elif new_status == enums.ChatMemberStatus.ADMINISTRATOR:
        action = "PROMOTED TO ADMIN"
    elif old_status == enums.ChatMemberStatus.ADMINISTRATOR:
        action = "ADMIN PRIVILEGES REMOVED"
    elif new_status == enums.ChatMemberStatus.BANNED:
        action = "BANNED"
    elif old_status == enums.ChatMemberStatus.BANNED:
        action = "UNBANNED"
    elif new_status == enums.ChatMemberStatus.RESTRICTED:
        action = "RESTRICTED / MUTED"
    elif old_status == enums.ChatMemberStatus.RESTRICTED:
        action = "RESTRICTIONS REMOVED"
    elif new_status == enums.ChatMemberStatus.LEFT:
        action = "LEFT GROUP"
    elif old_status in (enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED):
        action = "JOINED GROUP"
    else:
        action = f"MEMBER STATUS: {old_status} → {new_status}"

    await _send_log(
        chat_id,
        f'<tg-emoji emoji-id="{EMOJI_ADMIN}">🛡️</tg-emoji> '
        f"<b>{escape(action)}</b>\n"
        f"<b>User:</b> {_mention(subject)}\n"
        f"<b>User ID:</b> <code>{subject.id if subject else 'unknown'}</code>\n"
        f"<b>By:</b> {_mention(actor)}",
    )


# Poll PyTgCalls participant lists only for voice chats where ZeboraX is active.
# First poll establishes a baseline; later polls emit join/leave notifications.
_VC_MEMBER_CACHE = {}


async def _participant_watcher():
    while True:
        try:
            active_chat_ids = list(db.active_calls.keys())
            for stale_id in list(_VC_MEMBER_CACHE):
                if stale_id not in active_chat_ids:
                    _VC_MEMBER_CACHE.pop(stale_id, None)

            skip_ids = {int(app.id)} if getattr(app, "id", None) else set()
            for assistant_client in userbot.clients:
                if getattr(assistant_client, "id", None):
                    skip_ids.add(int(assistant_client.id))

            for chat_id in active_chat_ids:
                if not await _enabled(chat_id):
                    _VC_MEMBER_CACHE.pop(chat_id, None)
                    continue
                try:
                    # PyTgCalls reads the live voice-chat participant list.
                    call_client = await db.get_assistant(chat_id)
                    # The paired Pyrogram user session resolves profile names more
                    # reliably than the bot account for users it has never seen.
                    user_client = await db.get_client(chat_id)
                    participants = await call_client.get_participants(chat_id)
                    current_ids = {
                        int(participant.user_id)
                        for participant in (participants or [])
                        if getattr(participant, "user_id", None)
                        and int(participant.user_id) not in skip_ids
                    }

                    previous_ids = _VC_MEMBER_CACHE.get(chat_id)
                    _VC_MEMBER_CACHE[chat_id] = current_ids
                    if previous_ids is None:
                        continue

                    for user_id in list(current_ids - previous_ids)[:5]:
                        try:
                            user = None
                            role = "MEMBER"
                            try:
                                user = await user_client.get_users(user_id)
                            except Exception:
                                pass
                            try:
                                member = await user_client.get_chat_member(chat_id, user_id)
                                role = (
                                    "OWNER" if member.status == enums.ChatMemberStatus.OWNER
                                    else "ADMIN" if member.status == enums.ChatMemberStatus.ADMINISTRATOR
                                    else "MEMBER"
                                )
                            except Exception:
                                pass
                            await _send_log(
                                chat_id,
                                f'<tg-emoji emoji-id="{EMOJI_JOIN}">🟢</tg-emoji> '
                                "<b>#JoinedVc</b>\\n"
                                f"ⓘ <b>USER</b> — {_user_link(user_id, user)}\\n"
                                f"ⓘ <b>USER ID</b> — <code>{user_id}</code>\\n"
                                f"ⓘ <b>AUTH</b> — {role}",
                                with_button=True,
                            )
                        except Exception:
                            logger.exception("Failed to log VC join for user %s in chat %s", user_id, chat_id)

                    for user_id in list(previous_ids - current_ids)[:5]:
                        try:
                            user = None
                            try:
                                user = await user_client.get_users(user_id)
                            except Exception:
                                pass
                            await _send_log(
                                chat_id,
                                f'<tg-emoji emoji-id="{EMOJI_LEAVE}">🌙</tg-emoji> '
                                "<b>#LeftVc</b>\\n"
                                f"ⓘ <b>USER</b> — {_user_link(user_id, user)}\\n"
                                f"ⓘ <b>USER ID</b> — <code>{user_id}</code>",
                                with_button=True,
                            )
                        except Exception:
                            logger.exception("Failed to log VC leave for user %s in chat %s", user_id, chat_id)
                except Exception:
                    logger.exception("VC participant poll failed for chat %s", chat_id)
                    continue
        except Exception:
            logger.exception("VC participant watcher cycle failed")

        await asyncio.sleep(4)


tasks.append(asyncio.create_task(_participant_watcher()))
