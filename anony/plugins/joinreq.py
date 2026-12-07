# Copyright (c) 2026
# Join-request welcome DM, independently integrated for ˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪.

from html import escape

from pyrogram import filters, enums, types

from anony import app, config, db, logger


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
    text = (
        f"<blockquote>Welcome to {bot_name}!</blockquote>\n"
        f"Your join request for <b>{group_name}</b> has been received. "
        "The group admins will review it."
    )
    try:
        await app.send_message(user.id, text)
    except Exception as error:
        logger.info(f"Join-request DM could not be sent to {user.id}: {error}")
