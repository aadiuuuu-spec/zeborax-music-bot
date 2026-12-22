"""Group welcome cards and per-group welcome controls."""

import html

from pyrogram import enums, filters, types

from anony import app, config, db, logger, lang
from anony.helpers import buttons, user_mention


@app.on_message(filters.command(["welcome"]) & filters.group & ~app.bl_users)
async def welcome_setting(_, message: types.Message):
    if not message.from_user:
        return
    admins = await db.get_admins(message.chat.id)
    if message.from_user.id not in admins and message.from_user.id not in app.sudoers:
        return await buttons.rich_reply(message, "Only group admins can change welcome settings.")

    value = message.command[1].lower() if len(message.command) > 1 else "status"
    if value not in {"on", "off", "status"}:
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> <code>/welcome on</code>, <code>/welcome off</code> or <code>/welcome status</code>",
            expandable=False,
        )
    if value != "status":
        await db.set_welcome_enabled(message.chat.id, value == "on")
    enabled = await db.get_welcome_enabled(message.chat.id)
    await buttons.rich_reply(
        message,
        f"<b>New-member welcome cards: {'ON' if enabled else 'OFF'}</b>",
        expandable=False,
    )


@app.on_message(filters.new_chat_members & filters.group, group=8)
@lang.language()
async def greet_new_members(_, message: types.Message):
    if message.chat.type != enums.ChatType.SUPERGROUP:
        return
    if not await db.get_welcome_enabled(message.chat.id):
        return

    for member in message.new_chat_members:
        if member.is_bot or member.id == app.id:
            continue
        name = html.escape(" ".join(
            part for part in (member.first_name, member.last_name) if part
        ) or "there")
        group_name = html.escape(message.chat.title or "this group")
        mention = user_mention(member)
        card = (
            "<blockquote>"
            "<h2>✦ WELCOME TO THE GROUP ✦</h2>"
            f"<p>Welcome, {mention}!</p>"
            f"<p>You are now part of <b>{group_name}</b>.</p>"
            "<hr/>"
            f"<p>♫ Powered by <b>{html.escape(config.BOT_NAME)}</b></p>"
            "<p>Need music? Use <code>/play song name</code>.</p>"
            "</blockquote>"
        )
        media = None
        if config.START_IMG:
            try:
                media = [types.InputRichMessageMedia(
                    id="member_welcome_cover",
                    media=types.InputMediaPhoto(media=config.START_IMG),
                )]
            except Exception as exc:
                logger.warning(f"Could not prepare welcome artwork: {exc}")
        try:
            await buttons.rich_reply(
                message,
                card,
                reply_markup=buttons.start_key(message.lang, False),
                expandable=False,
                native_buttons=True,
                media=media,
                fallback=True,
            )
        except Exception as exc:
            logger.warning(
                f"Welcome card failed for user {member.id} in {message.chat.id}: {exc}"
            )
            try:
                await message.reply_text(
                    f"Welcome {name} to {group_name}! Use /play song name to start music."
                )
            except Exception:
                pass
