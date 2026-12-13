# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# Telegram Business / Secretary Mode support for ZeboraX Music.

from pyrogram import enums, filters, types

from anony import app, db, logger


DEFAULT_REPLY = (
    "Thanks for your message! I'll get back to you as soon as possible."
)


@app.on_business_connection()
async def _business_connection(_, connection: types.BusinessConnection):
    """Track Business connection lifecycle without exposing account details."""
    state = "enabled" if connection.is_enabled else "disabled"
    logger.info(
        "Telegram Business connection %s for account %s.",
        state,
        connection.user.id,
    )


@app.on_business_message()
async def _business_autoreply(_, message: types.Message):
    """Send the account owner's configured reply through the Business connection."""
    connection_id = message.business_connection_id
    if (
        not connection_id
        or message.outgoing
        or not message.from_user
        or message.chat.type != enums.ChatType.PRIVATE
    ):
        return

    # Do not auto-reply to slash commands or to messages sent by the account owner.
    if message.text and message.text.lstrip().startswith("/"):
        return

    try:
        connection = await app.get_business_connection(connection_id)
        if not connection.is_enabled:
            return
        rights = connection.rights
        if not rights or not rights.can_reply:
            return

        owner_id = connection.user.id
        if message.from_user.id == owner_id:
            return

        settings = await db.get_business_autoreply(owner_id)
        if not settings["enabled"] or not settings["text"].strip():
            return

        if not await db.business_reply_allowed(owner_id, message.chat.id):
            return

        # Message.reply_text carries business_connection_id automatically,
        # so Telegram sends the reply on behalf of the connected account.
        await message.reply_text(
            settings["text"],
            parse_mode=enums.ParseMode.DISABLED,
        )
        logger.info(
            "Telegram Business auto-reply sent for account %s.",
            owner_id,
        )
    except Exception:
        logger.exception(
            "Telegram Business auto-reply failed for connection %s.",
            connection_id,
        )


@app.on_message(filters.command("autoreply") & filters.private & ~app.bl_users)
async def _autoreply_settings(_, message: types.Message):
    """Enable/disable the connected account's automatic reply."""
    if not message.from_user:
        return

    args = message.command[1:]
    settings = await db.get_business_autoreply(message.from_user.id)

    if not args or args[0].lower() in {"status", "help"}:
        state = "ON 🟢" if settings["enabled"] else "OFF ⚪"
        return await message.reply_text(
            "<b>✦ TELEGRAM BUSINESS AUTOREPLY</b>\n\n"
            f"Status: <b>{state}</b>\n"
            "Cooldown: one automatic reply per chat every 6 hours.\n\n"
            "<code>/autoreply on</code> — enable\n"
            "<code>/autoreply off</code> — disable\n"
            "<code>/setreply your message</code> — change reply text\n"
            "<code>/resetreply</code> — restore the default text"
        )

    action = args[0].lower()
    if action not in {"on", "off"}:
        return await message.reply_text(
            "Use <code>/autoreply on</code> or <code>/autoreply off</code>."
        )

    enabled = action == "on"
    await db.set_business_autoreply(message.from_user.id, enabled=enabled)
    if enabled:
        await message.reply_text(
            "🟢 <b>Business auto-reply enabled.</b>\n"
            "I'll send your configured reply to eligible incoming private chats."
        )
    else:
        await message.reply_text("⚪ <b>Business auto-reply disabled.</b>")


@app.on_message(filters.command("setreply") & filters.private & ~app.bl_users)
async def _set_business_reply(_, message: types.Message):
    """Set a plain-text reply for the current Telegram account."""
    if not message.from_user:
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        return await message.reply_text(
            "Usage: <code>/setreply Thanks for messaging! I'll reply soon.</code>"
        )

    reply = parts[1].strip()
    if len(reply) > 3500:
        return await message.reply_text(
            "Keep the auto-reply under 3500 characters."
        )

    await db.set_business_autoreply(message.from_user.id, text=reply)
    await message.reply_text(
        "✦ <b>Your Business auto-reply text has been updated.</b>\n\n"
        "It will be used whenever <code>/autoreply on</code> is enabled."
    )


@app.on_message(filters.command("resetreply") & filters.private & ~app.bl_users)
async def _reset_business_reply(_, message: types.Message):
    """Restore the default auto-reply text."""
    if not message.from_user:
        return

    await db.set_business_autoreply(
        message.from_user.id,
        text=DEFAULT_REPLY,
    )
    await message.reply_text(
        "↺ <b>Default auto-reply restored.</b>\n\n"
        f"{DEFAULT_REPLY}"
    )
