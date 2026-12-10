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
        return await buttons.rich_reply(message, "Only group admins can change Join Request DM settings.")

    if len(message.command) != 2 or message.command[1].lower() not in ("on", "off"):
        state = "ON" if await _enabled(message.chat.id) else "OFF"
        return await buttons.rich_reply(
            message,
            f"Join Request Auto-DM is currently <b>{state}</b>.\n"
            "Use /joinreq on or /joinreq off."
        )

    enabled = message.command[1].lower() == "on"
    await _set_enabled(message.chat.id, enabled)
    await buttons.rich_reply(
        message,
        "Join Request Auto-DM enabled." if enabled
        else "Join Request Auto-DM disabled."
    )


def _review_markup(chat_id: int, user_id: int) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup([
        [
            types.InlineKeyboardButton(
                "✅ APPROVE",
                callback_data=f"joinreview approve {chat_id} {user_id}",
                style=enums.ButtonStyle.SUCCESS,
            ),
            types.InlineKeyboardButton(
                "❌ DECLINE",
                callback_data=f"joinreview decline {chat_id} {user_id}",
                style=enums.ButtonStyle.DANGER,
            ),
        ]
    ])


@app.on_chat_join_request()
async def send_join_request_dm(_, request: types.ChatJoinRequest):
    user = request.from_user
    chat = request.chat
    if not user or user.is_bot:
        return

    group_name = escape(chat.title or "this group")
    display_name = escape(" ".join(
        part for part in (user.first_name, user.last_name) if part
    ).strip() or "Unknown")
    mention = f'<a href="tg://user?id={user.id}">{display_name}</a>'
    username = f"@{escape(user.username)}" if user.username else "Not set"
    try:
        requested_at = request.date.strftime("%d %b %Y • %H:%M")
    except Exception:
        requested_at = "Just now"

    # Post an approval card in the group for admins.
    review_text = (
        "<h2>👑 ENTRY JOIN REQUEST</h2>"
        f"<blockquote><b>GROUP:</b> {group_name}<br>"
        f"🚨 <b>USER:</b> {mention}<br>"
        f"💬 <b>USERNAME:</b> {username}<br>"
        f"🆔 <b>USER ID:</b> <code>{user.id}</code><br>"
        f"🕒 <b>REQUESTED:</b> {requested_at}<br>"
        "🟢 <b>STATUS:</b> PENDING DECISION</blockquote>"
        "<footer>Awaiting admin approval...</footer>"
    )
    try:
        await buttons.rich_send(
            chat.id,
            review_text,
            reply_markup=_review_markup(chat.id, user.id),
            expandable=False,
            native_buttons=True,
        )
    except Exception as error:
        logger.warning(
            f"Could not post join-request review card in {chat.id}: {error}"
        )

    # Auto-DM is independently controlled by /joinreq on|off.
    if not await _enabled(chat.id):
        return

    bot_name = escape(config.BOT_NAME)
    recipient_id = getattr(request, "user_chat_id", None) or user.id
    media_blocks = None
    media_html = ""
    if config.START_IMG:
        media_blocks = [
            types.InputRichMessageMedia(
                id="join_cover",
                media=types.InputMediaPhoto(media=config.START_IMG),
            )
        ]
        media_html = '<img src="tg://photo?id=join_cover"/>'

    dm_text = (
        media_html
        + "<h2>👑 JOIN REQUEST RECEIVED</h2>"
        + "<blockquote>"
        + f"Hey {mention} 👋<br>"
        + f"Your request to join <b>{group_name}</b> has been received.<br>"
        + "The group admins will review it shortly."
        + "</blockquote>"
        + f"<h3>🎧 STREAM WITH {bot_name}</h3>"
        + "<blockquote>"
        + "♫ Music in voice chats<br>"
        + "⚡ Fast search • smooth playback<br>"
        + "📜 Queue • playlists • player controls<br>"
        + "<i>Try /play, /queue or /autoplay in your group.</i>"
        + "</blockquote>"
        + "<footer>Explore the music experience using the buttons below.</footer>"
    )
    try:
        try:
            await buttons.rich_send(
                recipient_id,
                dm_text,
                reply_markup=buttons.join_request_markup(),
                expandable=False,
                native_buttons=True,
                media=media_blocks,
            )
        except (ChatSendMediaForbidden, ChatSendPhotosForbidden):
            await buttons.rich_send(
                recipient_id,
                dm_text.replace(media_html, ""),
                reply_markup=buttons.join_request_markup(),
                expandable=False,
                native_buttons=True,
            )
    except Exception as error:
        logger.info(
            f"Join-request DM could not be sent to {user.id} "
            f"for chat {chat.id}: {error}"
        )


@app.on_callback_query(filters.regex(r"^joinreview (approve|decline) (-?\d+) (\d+)$") & ~app.bl_users)
async def review_join_request(_, query: types.CallbackQuery):
    action, chat_id, user_id = query.data.split()
    chat_id, user_id = int(chat_id), int(user_id)

    if not query.from_user or not await _is_admin(chat_id, query.from_user.id):
        return await query.answer(
            "Only group admins can review join requests.",
            show_alert=True,
        )

    try:
        if action == "approve":
            await app.approve_chat_join_request(chat_id, user_id)
            status = "✅ <b>APPROVED</b>"
            notice = "Join request approved."
        else:
            await app.decline_chat_join_request(chat_id, user_id)
            status = "❌ <b>DECLINED</b>"
            notice = "Join request declined."

        try:
            applicant = await app.get_users(user_id)
            applicant_name = escape(applicant.first_name or "Telegram User")
            applicant_username = (
                f"@{escape(applicant.username)}" if applicant.username else "Not set"
            )
            applicant_mention = (
                f'<a href="tg://user?id={user_id}">{applicant_name}</a>'
            )
        except Exception:
            applicant_username = "Not available"
            applicant_mention = f'<code>{user_id}</code>'
        try:
            group_title = escape((await app.get_chat(chat_id)).title or "Group")
        except Exception:
            group_title = "Group"

        updated = (
            "<h2>👑 JOIN REQUEST REVIEW</h2>"
            f"<blockquote><b>GROUP:</b> {group_title}<br>"
            f"<b>USER:</b> {applicant_mention}<br>"
            f"<b>USERNAME:</b> {applicant_username}<br>"
            f"<b>USER ID:</b> <code>{user_id}</code><br>"
            f"📌 <b>STATUS:</b> {status}</blockquote>"
            "<footer>Decision recorded by an admin.</footer>"
        )
        await buttons.rich_edit(query.message, updated, expandable=False)
        await query.answer(notice, show_alert=True)
    except Exception as error:
        logger.warning(
            f"Join-request review failed for {user_id} in {chat_id}: {error}"
        )
        await query.answer(
            "This request may already be handled or has expired.",
            show_alert=True,
        )
