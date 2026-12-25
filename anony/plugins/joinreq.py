# Copyright (c) 2026
"""Join-request review cards and optional applicant DM."""

from html import escape

from pyrogram import enums, filters, types

from anony import app, config, db, logger
from anony.helpers import buttons, user_mention


joinreq_settings = db.db.joinreq_settings
ENTRY_COVER = (
    "https://raw.githubusercontent.com/aadiuuuu-spec/zeborax-music-bot/"
    "main/2a3105fc-df2f-4d16-b2b3-656e421aaed5.jpeg"
)


async def _enabled(chat_id: int) -> bool:
    doc = await joinreq_settings.find_one({"_id": chat_id})
    return bool(doc.get("enabled", False)) if doc else False


async def _set_enabled(chat_id: int, enabled: bool) -> None:
    await joinreq_settings.update_one(
        {"_id": chat_id}, {"$set": {"enabled": enabled}}, upsert=True
    )


async def _send_join_card(
    chat_id: int,
    text: str,
    markup: types.InlineKeyboardMarkup,
) -> None:
    """Send join-request artwork with Rich buttons and a photo fallback."""
    uploaded = None
    try:
        media, uploaded = await buttons.prepare_rich_photo(
            chat_id, ENTRY_COVER, "entry_cover"
        )
        try:
            await buttons.rich_send(
                chat_id,
                text,
                reply_markup=markup,
                native_buttons=True,
                media=[media],
                fallback=False,
            )
        except Exception as exc:
            logger.warning(
                "Rich join-request card failed in %s; using photo fallback: %s",
                chat_id, exc,
            )
            await app.send_photo(
                chat_id,
                photo=uploaded.photo[-1].file_id,
                caption=buttons._legacy_text(text),
                reply_markup=markup,
            )
    except Exception as exc:
        logger.warning(
            "Join-request artwork unavailable in %s; sending text card: %s",
            chat_id, exc,
        )
        await buttons.rich_send(
            chat_id,
            text,
            reply_markup=markup,
            native_buttons=True,
            fallback=True,
        )
    finally:
        await buttons.delete_temporary_upload(uploaded)


async def _is_admin(chat_id: int, user_id: int) -> bool:
    try:
        member = await app.get_chat_member(chat_id, user_id)
        return member.status in (
            enums.ChatMemberStatus.OWNER,
            enums.ChatMemberStatus.ADMINISTRATOR,
        )
    except Exception as exc:
        logger.warning("Join-request admin check failed chat=%s user=%s: %s", chat_id, user_id, exc)
        return False


def _review_markup(chat_id: int, user_id: int) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup([[
        types.InlineKeyboardButton(
            "✅ APPROVE", callback_data=f"joinreview approve {chat_id} {user_id}",
            style=enums.ButtonStyle.SUCCESS,
        ),
        types.InlineKeyboardButton(
            "❌ DECLINE", callback_data=f"joinreview decline {chat_id} {user_id}",
            style=enums.ButtonStyle.DANGER,
        ),
    ]])


@app.on_message(filters.command("joinreq") & filters.group & ~app.bl_users)
async def joinreq_settings_command(_, message: types.Message):
    if not message.from_user or not await _is_admin(message.chat.id, message.from_user.id):
        return await buttons.rich_reply(
            message, "Only group admins can change Join Request DM settings."
        )
    if len(message.command) != 2 or message.command[1].lower() not in ("on", "off"):
        state = "ON" if await _enabled(message.chat.id) else "OFF"
        return await buttons.rich_reply(
            message,
            f"Join Request Auto-DM is currently <b>{state}</b>.\nUse /joinreq on or /joinreq off.",
        )
    enabled = message.command[1].lower() == "on"
    await _set_enabled(message.chat.id, enabled)
    await buttons.rich_reply(
        message,
        "Join Request Auto-DM enabled." if enabled else "Join Request Auto-DM disabled.",
    )


@app.on_chat_join_request()
async def send_join_request_dm(_, request: types.ChatJoinRequest):
    user, chat = request.from_user, request.chat
    if not user or user.is_bot:
        return

    group_name = escape(chat.title or "this group")
    mention = user_mention(user)
    username = f"@{escape(user.username)}" if user.username else "Not set"
    review_text = (
        "<h2>👑 ENTRY JOIN REQUEST</h2>"
        f"<blockquote><b>GROUP:</b> {group_name}<br>"
        f"<b>USER:</b> {mention}<br>"
        f"<b>USERNAME:</b> {username}<br>"
        f"<b>USER ID:</b> <code>{user.id}</code><br>"
        "🟢 <b>STATUS:</b> PENDING DECISION</blockquote>"
        "<footer>Review this request using the buttons below.</footer>"
    )
    try:
        await _send_join_card(
            chat.id, review_text, _review_markup(chat.id, user.id)
        )
    except Exception:
        logger.exception("Could not post join-request review card in %s", chat.id)

    if not await _enabled(chat.id):
        return

    bot_name = escape(config.BOT_NAME)
    recipient_id = getattr(request, "user_chat_id", None) or user.id
    dm_text = (
        "<h2>👑 JOIN REQUEST RECEIVED</h2>"
        "<blockquote>"
        f"Hey {mention} 👋<br>Your request to join <b>{group_name}</b> has been received.<br>"
        "The group admins will review it shortly."
        "</blockquote>"
        f"<h3>🎧 STREAM WITH {bot_name}</h3>"
        "<blockquote>♫ Music in voice chats<br>⚡ Fast search • smooth playback<br>"
        "📜 Queue • playlists • player controls<br>"
        "<i>Try /play, /queue or /autoplay in your group.</i></blockquote>"
    )
    try:
        await _send_join_card(
            recipient_id, dm_text, buttons.join_request_markup()
        )
    except Exception as exc:
        logger.info("Join-request DM unavailable user=%s chat=%s: %s", user.id, chat.id, exc)


@app.on_callback_query(
    filters.regex(r"^joinreview (approve|decline) (-?\d+) (\d+)$") & ~app.bl_users
)
async def review_join_request(_, query: types.CallbackQuery):
    if not query.message or not query.from_user:
        return await query.answer("This review card is unavailable.", show_alert=True)

    parts = query.data.split()
    if len(parts) != 4 or parts[0] != "joinreview":
        return await query.answer("Invalid join-request action.", show_alert=True)
    _, action, raw_chat_id, raw_user_id = parts
    chat_id, user_id = int(raw_chat_id), int(raw_user_id)

    if query.message.chat.id != chat_id:
        return await query.answer("This button belongs to another group.", show_alert=True)
    if not await _is_admin(chat_id, query.from_user.id):
        return await query.answer("Only group admins can review join requests.", show_alert=True)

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
            applicant_mention = user_mention(applicant)
            applicant_username = f"@{escape(applicant.username)}" if applicant.username else "Not set"
        except Exception:
            applicant_mention, applicant_username = user_mention(user_id), "Not available"
        group_title = escape(query.message.chat.title or "Group")
        updated = (
            "<h2>👑 JOIN REQUEST REVIEW</h2>"
            f"<blockquote><b>GROUP:</b> {group_title}<br>"
            f"<b>USER:</b> {applicant_mention}<br>"
            f"<b>USERNAME:</b> {applicant_username}<br>"
            f"<b>USER ID:</b> <code>{user_id}</code><br>"
            f"📌 <b>STATUS:</b> {status}</blockquote>"
            f"<footer>Reviewed by {user_mention(query.from_user)}.</footer>"
        )
        await buttons.rich_edit(
            query.message, updated, reply_markup=None, native_buttons=False, fallback=True
        )
        await query.answer(notice, show_alert=True)
    except Exception as exc:
        logger.exception(
            "Join-request decision failed action=%s chat=%s user=%s: %s",
            action, chat_id, user_id, exc,
        )
        await query.answer(
            "Telegram rejected this action. Check that I am an admin with Invite Users permission and that the request is still pending.",
            show_alert=True,
        )
