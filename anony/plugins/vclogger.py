# Copyright (c) 2026 ˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪ contributors.
# VC logger design and event flow adapted from Vanshika Music.
# Reference: https://github.com/Mysteriousbots/VANSHIKA_MUSIC

import asyncio
import inspect

from pyrogram import enums, filters, types

from anony import app, db, logger, tasks, userbot
from anony.helpers import buttons, user_mention


EMOJI_VC = "5933749305155260825"
EMOJI_LEAVE = "5407085262675138025"
EMOJI_JOIN = "5219943216781995020"
EMOJI_ADMIN = "5219899949281453881"
EMOJI_ON = "5084979757905347540"
EMOJI_OFF = "5927022501606460935"
EMOJI_CLOSE = "5122933683820430249"

_SMALL_CAPS = str.maketrans({
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ",
    "f": "ꜰ", "g": "ɢ", "h": "ʜ", "i": "ɪ", "j": "ᴊ",
    "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ", "o": "ᴏ",
    "p": "ᴘ", "q": "ǫ", "r": "ʀ", "s": "s", "t": "ᴛ",
    "u": "ᴜ", "v": "ᴠ", "w": "ᴡ", "x": "x", "y": "ʏ", "z": "ᴢ",
})

_HAS_ICON = (
    "icon_custom_emoji_id"
    in inspect.signature(types.InlineKeyboardButton.__init__).parameters
)


def _btn(text, emoji_id=None, **kwargs):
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


def _vclog_text(enabled: bool) -> str:
    status = "ᴇɴᴀʙʟᴇᴅ" if enabled else "ᴅɪsᴀʙʟᴇᴅ"
    return (
        "<blockquote>"
        f'<tg-emoji emoji-id="{EMOJI_VC}">🎧</tg-emoji> '
        "<b>ᴠᴄ ʟᴏɢɢᴇʀ</b><br><br>"
        "sᴇɴᴅs ᴀʟᴇʀᴛs ᴡʜᴇɴ ᴍᴇᴍʙᴇʀs ᴊᴏɪɴ ᴏʀ ʟᴇᴀᴠᴇ ᴛʜᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ.<br><br>"
        f"<b>• sᴛᴀᴛᴜs :</b> <code>{status}</code>"
        "</blockquote>"
    )


def _vclog_markup(chat_id: int, enabled: bool):
    return types.InlineKeyboardMarkup([
        [_btn(
            "ᴠᴄ ʟᴏɢɢᴇʀ : ᴏɴ" if enabled else "ᴠᴄ ʟᴏɢɢᴇʀ : ᴏꜰꜰ",
            EMOJI_ON if enabled else EMOJI_OFF,
            callback_data=f"vclog_toggle|{chat_id}",
            style=enums.ButtonStyle.SUCCESS if enabled else enums.ButtonStyle.DANGER,
        )],
        [_btn("ᴄʟᴏsᴇ", EMOJI_CLOSE, callback_data="close",
              style=enums.ButtonStyle.DEFAULT)],
    ])


_CHAT_LINK_CACHE = {}


async def _vc_markup(chat_id: int, style=None):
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

    return types.InlineKeyboardMarkup([[
        _btn("ᴊᴏɪɴ ᴠᴄ", EMOJI_VC, url=url,
             style=style or enums.ButtonStyle.SUCCESS)
    ]])


async def _delete_event_later(message: types.Message):
    """Delete a VC event alert after 10 seconds without blocking the watcher."""
    try:
        await asyncio.sleep(10)
        await message.delete()
    except Exception:
        # The message may already be deleted or the bot may have lost permission.
        pass


async def _send_event(chat_id: int, text: str, join_button: bool = False):
    # Post VC events in the monitored group, then remove them after 10 seconds.
    if not await _enabled(chat_id):
        return
    try:
        markup = await _vc_markup(chat_id) if join_button else None
        text = f"<blockquote>{text}</blockquote>"
        sent = await buttons.rich_send(
            chat_id,
            text,
            reply_markup=markup,
            expandable=False,
            native_buttons=bool(markup),
        )
        task = asyncio.create_task(_delete_event_later(sent))
        tasks.append(task)
        task.add_done_callback(lambda done: tasks.remove(done) if done in tasks else None)
    except Exception:
        logger.exception("VC logger could not post event in group %s", chat_id)


async def _get_user_meta(chat_id: int, user_id: int):
    try:
        user = await app.get_users(int(user_id))
        mention = user_mention(user)
    except Exception:
        mention = user_mention(int(user_id))

    role = "ᴍᴇᴍʙᴇʀ"
    try:
        member = await app.get_chat_member(chat_id, int(user_id))
        if member.status == enums.ChatMemberStatus.OWNER:
            role = "ᴏᴡɴᴇʀ"
        elif member.status == enums.ChatMemberStatus.ADMINISTRATOR:
            role = "ᴀᴅᴍɪɴ"
    except Exception:
        pass
    return mention, role


@app.on_message(filters.command(["vclogger", "vclog"]) & filters.group & ~app.bl_users)
async def vclogger_command(client, message: types.Message):
    if not message.from_user or not await _is_admin(
        client, message.chat.id, message.from_user.id
    ):
        return await buttons.rich_reply(message, 
            "<blockquote><b>ᴏɴʟʏ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴄᴀɴ ᴄʜᴀɴɢᴇ ᴠᴄ ʟᴏɢɢᴇʀ.</b></blockquote>"
        )

    chat_id = message.chat.id
    if len(message.command) >= 2:
        arg = message.command[1].strip().lower()
        if arg in ("on", "enable"):
            enabled = True
        elif arg in ("off", "disable"):
            enabled = False
        else:
            enabled = await _enabled(chat_id)
    else:
        enabled = await _enabled(chat_id)

    if len(message.command) >= 2 and message.command[1].strip().lower() in (
        "on", "enable", "off", "disable"
    ):
        await _set_enabled(chat_id, enabled)

    await buttons.rich_reply(
        message, _vclog_text(enabled),
        reply_markup=_vclog_markup(chat_id, enabled),
    )


@app.on_callback_query(filters.regex(r"^vclog_toggle\|") & ~app.bl_users)
async def vclog_toggle_callback(client, query: types.CallbackQuery):
    try:
        chat_id = int(query.data.split("|", 1)[1])
    except (ValueError, IndexError):
        return await query.answer("Invalid logger setting.", show_alert=True)

    if not query.from_user or not await _is_admin(app, chat_id, query.from_user.id):
        return await query.answer("ᴏɴʟʏ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴄᴀɴ ᴛᴏɢɢʟᴇ ᴛʜɪs.", show_alert=True)

    enabled = not await _enabled(chat_id)
    await _set_enabled(chat_id, enabled)
    await query.answer("ᴠᴄ ʟᴏɢɢᴇʀ : ᴏɴ" if enabled else "ᴠᴄ ʟᴏɢɢᴇʀ : ᴏꜰꜰ")
    try:
        await buttons.rich_edit(
            query.message, _vclog_text(enabled),
            reply_markup=_vclog_markup(chat_id, enabled),
        )
    except Exception:
        logger.exception("Could not update VC logger settings card in %s", chat_id)


@app.on_message(filters.video_chat_started & filters.group)
async def vc_started_handler(_, message: types.Message):
    await _send_event(
        message.chat.id,
        f'<tg-emoji emoji-id="{EMOJI_VC}">🎧</tg-emoji> '
        "<b>ᴠᴏɪᴄᴇ ᴄʜᴀᴛ sᴛᴀʀᴛᴇᴅ</b>",
        join_button=True,
    )


@app.on_message(filters.video_chat_ended & filters.group)
async def vc_ended_handler(_, message: types.Message):
    _VC_MEMBER_CACHE.pop(message.chat.id, None)
    await _send_event(
        message.chat.id,
        f'<tg-emoji emoji-id="{EMOJI_LEAVE}">🌙</tg-emoji> '
        "<b>ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ᴇɴᴅᴇᴅ</b>",
    )


@app.on_message(filters.video_chat_members_invited & filters.group)
async def vc_invited_handler(_, message: types.Message):
    if not await _enabled(message.chat.id) or not message.video_chat_members_invited:
        return
    users = message.video_chat_members_invited.users or []
    if not users:
        return
    inviter = user_mention(message.from_user) if message.from_user else "ᴀᴅᴍɪɴ"
    invited = ", ".join(user_mention(user) for user in users[:5])
    await _send_event(
        message.chat.id,
        f'<tg-emoji emoji-id="{EMOJI_VC}">🎧</tg-emoji> '
        f"<b>{inviter}</b> ɪɴᴠɪᴛᴇᴅ <b>{invited}</b> ᴛᴏ ᴠᴄ.",
        join_button=True,
    )


@app.on_chat_member_updated()
async def member_activity_logger(_, update: types.ChatMemberUpdated):
    chat_id = update.chat.id
    if not await _enabled(chat_id):
        return
    old, new = update.old_chat_member, update.new_chat_member
    if not old or not new:
        return
    old_status, new_status = old.status, new.status
    old_privileges = getattr(old, "privileges", None)
    new_privileges = getattr(new, "privileges", None)
    if old_status == new_status and old_privileges == new_privileges:
        return

    subject = new.user or old.user
    actor = update.from_user
    if old_status == new_status:
        action = "ᴀᴅᴍɪɴ ᴘʀɪᴠɪʟᴇɢᴇs ᴜᴘᴅᴀᴛᴇᴅ"
    elif new_status == enums.ChatMemberStatus.ADMINISTRATOR:
        action = "ᴘʀᴏᴍᴏᴛᴇᴅ ᴛᴏ ᴀᴅᴍɪɴ"
    elif old_status == enums.ChatMemberStatus.ADMINISTRATOR:
        action = "ᴀᴅᴍɪɴ ᴘʀɪᴠɪʟᴇɢᴇs ʀᴇᴍᴏᴠᴇᴅ"
    elif new_status == enums.ChatMemberStatus.BANNED:
        action = "ʙᴀɴɴᴇᴅ"
    elif old_status == enums.ChatMemberStatus.BANNED:
        action = "ᴜɴʙᴀɴɴᴇᴅ"
    elif new_status == enums.ChatMemberStatus.RESTRICTED:
        action = "ʀᴇsᴛʀɪᴄᴛᴇᴅ / ᴍᴜᴛᴇᴅ"
    elif old_status == enums.ChatMemberStatus.RESTRICTED:
        action = "ʀᴇsᴛʀɪᴄᴛɪᴏɴs ʀᴇᴍᴏᴠᴇᴅ"
    elif new_status == enums.ChatMemberStatus.LEFT:
        action = "ʟᴇꜰᴛ ɢʀᴏᴜᴘ"
    else:
        action = "ᴍᴇᴍʙᴇʀ sᴛᴀᴛᴜs ᴜᴘᴅᴀᴛᴇᴅ"

    user_name = user_mention(subject) if subject else "ᴜɴᴋɴᴏᴡɴ"
    user_id = subject.id if subject else 0
    by = user_mention(actor) if actor else "ᴜɴᴋɴᴏᴡɴ"
    await _send_event(
        chat_id,
        f'<tg-emoji emoji-id="{EMOJI_ADMIN}">🛡️</tg-emoji> '
        f"<b>{action}</b><br><br>"
        f"<b>• ᴜsᴇʀ :</b> {user_name}<br>"
        f"<b>• ɪᴅ :</b> <code>{user_id}</code><br>"
        f"<b>• ʙʏ :</b> {by}",
    )


_VC_MEMBER_CACHE = {}
_VC_WATCH_DISABLED = set()


async def _participant_watcher():
    while True:
        try:
            # Monitor every group that enabled VC logging, not only groups where
            # this bot is currently streaming music. VC join/leave alerts must
            # work even when playback is idle.
            active_chat_ids = set(db.active_calls.keys())
            async for setting in db.cache.find({"_id": {"$regex": "^vclog_"}, "enabled": True}):
                try:
                    active_chat_ids.add(int(str(setting["_id"])[6:]))
                except (KeyError, TypeError, ValueError):
                    continue
            active_chat_ids = list(active_chat_ids)
            for stale_id in list(_VC_MEMBER_CACHE):
                if stale_id not in active_chat_ids:
                    _VC_MEMBER_CACHE.pop(stale_id, None)

            skip_ids = {int(app.id)} if getattr(app, "id", None) else set()
            for assistant_client in userbot.clients:
                if getattr(assistant_client, "id", None):
                    skip_ids.add(int(assistant_client.id))

            for chat_id in active_chat_ids:
                if chat_id in _VC_WATCH_DISABLED:
                    continue
                if not await _enabled(chat_id):
                    _VC_MEMBER_CACHE.pop(chat_id, None)
                    continue
                try:
                    # get_assistant() returns a PyTgCalls streaming client, which does not
                    # expose the participant-list API. Vanshika's watcher uses the
                    # assigned Pyrogram/Kurigram assistant client instead.
                    assistant = await db.get_client(chat_id)
                    # Kurigram's get_participants() lists ordinary group members.
                    # get_call_members() is the dedicated API for live voice-chat members.
                    current_ids = set()
                    async for participant in assistant.get_call_members(chat_id):
                        participant_chat = getattr(participant, "chat", None)
                        participant_id = getattr(participant_chat, "id", None)
                        if (
                            participant_id
                            and not getattr(participant, "is_left", False)
                            and int(participant_id) not in skip_ids
                        ):
                            current_ids.add(int(participant_id))

                    previous_ids = _VC_MEMBER_CACHE.get(chat_id)
                    _VC_MEMBER_CACHE[chat_id] = current_ids
                    if previous_ids is None:
                        continue

                    for user_id in list(current_ids - previous_ids)[:5]:
                        mention, role = await _get_user_meta(chat_id, user_id)
                        await _send_event(
                            chat_id,
                            f'<tg-emoji emoji-id="{EMOJI_VC}">🎧</tg-emoji> '
                            "<b>ᴊᴏɪɴᴇᴅ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ</b><br><br>"
                            f"<b>• ᴜsᴇʀ :</b> {mention}<br>"
                            f"<b>• ɪᴅ :</b> <code>{user_id}</code><br>"
                            f"<b>• ᴀᴜᴛʜ :</b> {role}",
                            join_button=True,
                        )

                    for user_id in list(previous_ids - current_ids)[:5]:
                        mention, _ = await _get_user_meta(chat_id, user_id)
                        await _send_event(
                            chat_id,
                            f'<tg-emoji emoji-id="{EMOJI_LEAVE}">🌙</tg-emoji> '
                            "<b>ʟᴇꜰᴛ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ</b><br><br>"
                            f"<b>• ᴜsᴇʀ :</b> {mention}<br>"
                            f"<b>• ɪᴅ :</b> <code>{user_id}</code>",
                            join_button=True,
                        )
                except Exception as error:
                    # Telegram invalidates a user session when the same auth key
                    # is active in multiple processes. Retrying every 4 seconds
                    # only creates noise and more failing RPCs; pause this
                    # group's watcher until the service is restarted.
                    if type(error).__name__ == "AuthKeyDuplicated":
                        _VC_WATCH_DISABLED.add(chat_id)
                        _VC_MEMBER_CACHE.pop(chat_id, None)
                        logger.error(
                            "VC watcher paused for group %s: assistant session "
                            "was duplicated. Stop other copies and re-login once.",
                            chat_id,
                        )
                        continue
                    logger.exception("VC participant watcher failed for group %s", chat_id)
        except Exception:
            logger.exception("VC participant watcher cycle failed")

        await asyncio.sleep(4)


tasks.append(asyncio.create_task(_participant_watcher()))

