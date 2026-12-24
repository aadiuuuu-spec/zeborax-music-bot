"""Per-group keyword filters, saved replies and scheduled night mode."""

import asyncio
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from pyrogram import enums, filters, types

from anony import app, db, logger
from anony.helpers import admin_check, buttons

_SETTINGS = db.db.group_settings
_TZ = ZoneInfo("Asia/Kolkata")
_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,32}$")
_night_task = None


def _parts(text):
    return (text or "").split(None, 2)[1:]


@app.on_message(filters.command("filter") & filters.group & ~app.bl_users)
@admin_check
async def add_filter(_, message: types.Message):
    args = _parts(message.text)
    if not args or not _NAME.fullmatch(args[0]):
        return await buttons.rich_reply(
            message,
            "<b>Usage:</b> Reply to a text message with <code>/filter keyword</code>, "
            "or use <code>/filter keyword automatic reply text</code>.",
            expandable=False,
        )

    keyword = args[0].casefold()
    # A reply can supply the saved response; inline text remains supported.
    replied = message.reply_to_message
    response = " ".join(args[1:]).strip() if len(args) > 1 else ""
    if not response and replied:
        response = (replied.text or replied.caption or "").strip()
    if not response:
        return await buttons.rich_reply(
            message,
            "No reply text provided. Reply to a text message with "
            "<code>/filter keyword</code>, or add the response after the keyword.",
            expandable=False,
        )
    if len(response) > 1500:
        return await buttons.rich_reply(
            message, "Automatic replies are limited to 1,500 characters."
        )

    doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
    items = [
        item for item in doc.get("filters", [])
        if str(item.get("keyword", "")).casefold() != keyword
    ]
    items.append({"keyword": keyword, "response": response})
    await _SETTINGS.update_one(
        {"_id": message.chat.id}, {"$set": {"filters": items}}, upsert=True
    )
    await buttons.rich_reply(
        message, f"Saved automatic reply for <code>{keyword}</code>."
    )


@app.on_message(filters.command("unfilter") & filters.group & ~app.bl_users)
@admin_check
async def remove_filter(_, message: types.Message):
    args = _parts(message.text)
    if not args:
        return await buttons.rich_reply(message, "Usage: <code>/unfilter keyword</code>")
    keyword = args[0].casefold()
    result = await _SETTINGS.update_one(
        {"_id": message.chat.id},
        {"$pull": {"filters": {"keyword": keyword}}},
    )
    await buttons.rich_reply(
        message,
        f"Removed filter <code>{keyword}</code>."
        if result.modified_count else f"No filter named <code>{keyword}</code> was found.",
    )


@app.on_message(filters.command("filters") & filters.group & ~app.bl_users)
async def list_filters(_, message: types.Message):
    doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
    items = doc.get("filters", [])
    if not items:
        return await buttons.rich_reply(message, "No keyword filters are configured.")
    rows = [f"• <code>{item['keyword']}</code>" for item in items[:60]]
    await buttons.rich_reply(message, "<b>GROUP FILTERS</b>\n" + "\n".join(rows), expandable=False)


@app.on_message(filters.command("sreply") & filters.group & ~app.bl_users)
@admin_check
async def save_reply(_, message: types.Message):
    args = _parts(message.text)
    if len(args) < 2 or not _NAME.fullmatch(args[0]):
        return await buttons.rich_reply(message, "Usage: <code>/sreply name reply text</code>")
    name, response = args[0].lower(), args[1].strip()
    if len(response) > 1500:
        return await buttons.rich_reply(message, "Saved replies are limited to 1,500 characters.")
    doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
    items = [item for item in doc.get("saved_replies", []) if item.get("name") != name]
    items.append({"name": name, "response": response})
    await _SETTINGS.update_one(
        {"_id": message.chat.id}, {"$set": {"saved_replies": items}}, upsert=True
    )
    await buttons.rich_reply(message, f"Saved reply <code>{name}</code>.")


@app.on_message(filters.command("getreply") & filters.group & ~app.bl_users)
async def get_reply(_, message: types.Message):
    args = _parts(message.text)
    if not args:
        return await buttons.rich_reply(message, "Usage: <code>/getreply name</code>")
    doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
    item = next((x for x in doc.get("saved_replies", []) if x.get("name") == args[0].lower()), None)
    if not item:
        return await buttons.rich_reply(message, "Saved reply not found.")
    await message.reply_text(item.get("response", ""), disable_web_page_preview=True)


@app.on_message(filters.command("delreply") & filters.group & ~app.bl_users)
@admin_check
async def delete_reply(_, message: types.Message):
    args = _parts(message.text)
    if not args:
        return await buttons.rich_reply(message, "Usage: <code>/delreply name</code>")
    result = await _SETTINGS.update_one(
        {"_id": message.chat.id},
        {"$pull": {"saved_replies": {"name": args[0].lower()} }},
    )
    await buttons.rich_reply(
        message,
        "Saved reply deleted." if result.modified_count else "Saved reply not found.",
    )


@app.on_message(filters.command("replies") & filters.group & ~app.bl_users)
async def list_replies(_, message: types.Message):
    doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
    names = [item.get("name", "") for item in doc.get("saved_replies", [])]
    if not names:
        return await buttons.rich_reply(message, "No saved replies in this group.")
    await buttons.rich_reply(message, "<b>SAVED REPLIES</b>\n" + "\n".join(
        f"• <code>{name}</code>" for name in names[:60]
    ), expandable=False)


@app.on_message(
    filters.group & filters.text & ~filters.bot & ~filters.via_bot & ~app.bl_users,
    group=-1,
)
async def keyword_filter_watcher(_, message: types.Message):
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return
    doc = await _SETTINGS.find_one({"_id": message.chat.id}, {"filters": 1}) or {}
    lowered = text.casefold()
    for item in doc.get("filters", []):
        keyword = str(item.get("keyword", "")).casefold()
        response = str(item.get("response", "")).strip()
        if keyword and response and keyword in lowered:
            await message.reply_text(response, disable_web_page_preview=True)
            break


def _in_quiet_hours(now, start, end):
    current = now.hour * 60 + now.minute
    sh, sm = map(int, start.split(":"))
    eh, em = map(int, end.split(":"))
    begin, finish = sh * 60 + sm, eh * 60 + em
    return begin <= current < finish if begin < finish else current >= begin or current < finish


def _permission_snapshot(permissions):
    fields = (
        "can_send_messages", "can_send_media_messages", "can_send_polls",
        "can_send_other_messages", "can_add_web_page_previews",
        "can_change_info", "can_invite_users", "can_pin_messages",
        "can_manage_topics", "can_send_audios", "can_send_documents",
        "can_send_photos", "can_send_videos", "can_send_video_notes",
        "can_send_voice_notes",
    )
    return {name: getattr(permissions, name, None) for name in fields}


async def _nightmode_loop():
    while True:
        try:
            now = datetime.now(_TZ)
            cursor = _SETTINGS.find({"night_enabled": True})
            async for doc in cursor:
                chat_id = int(doc["_id"])
                start, end = doc.get("night_start"), doc.get("night_end")
                if not start or not end:
                    continue
                should_lock = _in_quiet_hours(now, start, end)
                active = bool(doc.get("night_active", False))
                if should_lock == active:
                    continue
                try:
                    if should_lock:
                        chat = await app.get_chat(chat_id)
                        snapshot = _permission_snapshot(chat.permissions)
                        await _SETTINGS.update_one(
                            {"_id": chat_id},
                            {"$set": {"night_original_permissions": snapshot}},
                        )
                        await app.set_chat_permissions(
                            chat_id,
                            types.ChatPermissions(can_send_messages=False),
                        )
                        await _SETTINGS.update_one(
                            {"_id": chat_id}, {"$set": {"night_active": True}}
                        )
                    else:
                        snapshot = doc.get("night_original_permissions") or {}
                        await app.set_chat_permissions(
                            chat_id, types.ChatPermissions(**snapshot)
                        )
                        await _SETTINGS.update_one(
                            {"_id": chat_id},
                            {"$set": {"night_active": False}},
                        )
                except Exception as exc:
                    logger.warning("Night mode update failed in %s: %s", chat_id, exc)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Night mode scheduler error: %s", exc)
        await asyncio.sleep(60)


@app.on_message(filters.command("nightmode") & filters.group & ~app.bl_users)
@admin_check
async def nightmode_command(_, message: types.Message):
    args = _parts(message.text)
    if not args or args[0].lower() == "status":
        doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
        enabled = bool(doc.get("night_enabled"))
        schedule = f"{doc.get('night_start', '22:00')}–{doc.get('night_end', '07:00')} IST"
        return await buttons.rich_reply(
            message,
            f"Night mode: <b>{'ON' if enabled else 'OFF'}</b>\nSchedule: <code>{schedule}</code>",
            expandable=False,
        )
    action = args[0].lower()
    if action == "off":
        doc = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
        if doc.get("night_active"):
            try:
                await app.set_chat_permissions(
                    message.chat.id,
                    types.ChatPermissions(**(doc.get("night_original_permissions") or {})),
                )
            except Exception as exc:
                return await buttons.rich_reply(
                    message, f"Could not restore group permissions: <code>{type(exc).__name__}</code>"
                )
        await _SETTINGS.update_one(
            {"_id": message.chat.id},
            {"$set": {"night_enabled": False, "night_active": False}},
            upsert=True,
        )
        return await buttons.rich_reply(message, "Night mode disabled; saved group permissions restored.")
    if action != "on":
        return await buttons.rich_reply(
            message,
            "Usage: <code>/nightmode on 22:00 07:00</code>, <code>/nightmode off</code> or <code>/nightmode status</code>",
            expandable=False,
        )
    if len(args) != 3:
        return await buttons.rich_reply(message, "Usage: <code>/nightmode on 22:00 07:00</code>")
    try:
        parsed = []
        for value in args[1:]:
            hour, minute = map(int, value.split(":"))
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError
            parsed.append((hour, minute))
        if parsed[0] == parsed[1]:
            raise ValueError
    except (ValueError, TypeError):
        return await buttons.rich_reply(
            message, "Use two different valid 24-hour times, e.g. 22:00 07:00."
        )
    existing = await _SETTINGS.find_one({"_id": message.chat.id}) or {}
    await _SETTINGS.update_one(
        {"_id": message.chat.id},
        {"$set": {
            "night_enabled": True,
            "night_start": args[1],
            "night_end": args[2],
            "night_active": bool(existing.get("night_active", False)),
        }},
        upsert=True,
    )
    await buttons.rich_reply(
        message,
        f"Night mode scheduled: <code>{args[1]}–{args[2]} IST</code>. "
        "I need permission to restrict and restore group messages.",
        expandable=False,
    )


_night_task = asyncio.create_task(_nightmode_loop())
