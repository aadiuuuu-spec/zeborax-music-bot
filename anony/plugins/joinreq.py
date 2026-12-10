# Copyright (c) 2026
# Join-request welcome DM, independently integrated for ˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪.

from html import escape

from pyrogram import filters, enums, types

from anony import app, config, db, logger
from anony.helpers import buttons


joinreq_settings = db.db.joinreq_settings


async def _enabled(chat_id: int) -> bool:
    doc = await joinreq_settings.find_one({"_id": chat_id})
    return bool(doc.get("enabled", False)) if doc else False


async def _set_enabled(chat_id: int, enabled: bool) -> None:
    await joinreq_settings.update_one(
        {"_id": chat_id},
        {"$set": {"enabled": enabled}},
        upsert=True,
    )


async def _is_admin(chat_id: int, user_id: int) -> bool:
    try:
        member = await app.get_chat_member(chat_id, user_id)
        return member.status in (
            enums.ChatMemberStatus.OWNER,
            enums.ChatMemberStatus.ADMINISTRATOR,
        )
    except Exception:
        return False


@app.on_message(filters.command("joinreq") & filters.group & ~app.bl_users)
async def joinreq_settings_command(_, message: types.Message):
    if not message.from_user or not await _is_admin(message.chat.id, message.from_user.id):
        return await message.reply_text("Only group admins can change Join Request DM settings.")

    if len(message.command) != 2 or message.command[1].lower() not in ("on", "off"):
        state = "ON" if await _enabled(message.chat.id) else "OFF"
        return await message.reply_text(
            f"Join Request Auto-DM is currently **{state}**.\n"
            "Use /joinreq on or /joinreq off."
        )

    enabled = message.command[1].lower() == "on"
    await _set_enabled(message.chat.id, enabled)
    await message.reply_text(
        "Join Request Auto-DM enabled." if enabled
        else "Join Request Auto-DM disabled."
    )


@app.on_chat_join_request()
async def send_join_request_dm(_, request: types.ChatJoinRequest):
    user = request.from_user
    chat = request.chat
    if not user or user.is_bot or not await _enabled(chat.id):
        return

    bot_name = escape(config.BOT_NAME)
    group_name = escape(chat.title or "this group")
    display_name = escape(" ".join(
        part for part in (user.first_name, user.last_name) if part
    ).strip() or "there")
    mention = f'<a href="tg://user?id={user.id}">{display_name}</a>'
    text = (
        "👑 <b>JOIN REQUEST RECEIVED</b>\\n"
        "<blockquote>"
        f"Hey {mention} 👋\\n"
        f"Your request to join <b>{group_name}</b> has been received.\\n"
        "The group admins will review it shortly."
        "</blockquote>\\n"
        "<blockquote>"
        f"🎧 <b>MEANWHILE, STREAM MUSIC WITH {bot_name}</b>\\n"
        "♫ Music in voice chats\\n"
        "⚡ Fast search • smooth playback\\n"
        "📜 Queue • playlists • player controls\\n"
        "<i>Try /play, /queue or /autoplay in your group.</i>"
        "</blockquote>\\n"
        "<i>Explore the music experience using the buttons below.</i>"
    )
    # Telegram exposes user_chat_id for a short private-contact window after
    # a join request. Fall back to the regular user ID on compatible builds.
    recipient_id = getattr(request, "user_chat_id", None) or user.id
    try:
        await app.send_photo(
            chat_id=recipient_id,
            photo=config.START_IMG,
            caption=text,
            reply_markup=buttons.join_request_markup(),
        )
    except Exception as error:
        logger.info(
            f"Join-request DM could not be sent to {user.id} "
            f"for chat {chat.id}: {error}"
        )
