"""Community and utility commands adapted for ZeboraX Music."""
import asyncio
import html
import re
import textwrap
import time
from io import BytesIO
from urllib.parse import quote

import aiohttp
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from pyrogram import enums, errors, filters, types

from anony import app, config, db, lang, logger
from anony.helpers import admin_check, buttons, user_mention

_afk = db.db.afk
_karma = db.db.karma
_settings = db.db.group_settings
_tag_tasks = {}
MAX_TAGALL_MEMBERS = 500


def _safe(value):
    return html.escape(str(value or ""), quote=True)


def _duration(seconds):
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds}s"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {seconds}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m"


async def _is_karma_enabled(chat_id):
    doc = await _settings.find_one({"_id": chat_id}) or {}
    return bool(doc.get("karma_enabled", False))


@app.on_message(filters.command(["afk", "brb"]) & filters.group & ~app.bl_users)
async def afk_command(_, message):
    user = message.from_user
    if not user:
        return
    current = await _afk.find_one({"_id": user.id})
    if current:
        await _afk.delete_one({"_id": user.id})
        away = _duration(time.time() - current.get("since", time.time()))
        reason = current.get("reason")
        suffix = f" Reason: <i>{_safe(reason)}</i>" if reason else ""
        return await message.reply_text(
            f"Welcome back, {user_mention(user)}. You were away for {away}.{suffix}"
        )
    reason = message.text.split(None, 1)[1].strip()[:160] if len(message.command) > 1 else ""
    await _afk.update_one(
        {"_id": user.id},
        {"$set": {"since": time.time(), "reason": reason, "name": user.first_name or "User"}},
        upsert=True,
    )
    suffix = f"\nReason: <i>{_safe(reason)}</i>" if reason else ""
    await message.reply_text(f"💤 {user_mention(user)} is now AFK.{suffix}")


@app.on_message(
    filters.group & filters.text & ~filters.bot & ~filters.via_bot & ~app.bl_users,
    group=5,
)
async def afk_watcher(_, message):
    user = message.from_user
    if not user:
        return
    text = message.text or ""
    if text.startswith("/") and text.split(None, 1)[0].split("@", 1)[0].lower() in ("/afk", "/brb"):
        return
    own = await _afk.find_one({"_id": user.id})
    if own:
        await _afk.delete_one({"_id": user.id})
        away = _duration(time.time() - own.get("since", time.time()))
        await message.reply_text(f"Welcome back, {user_mention(user)}. You were away for {away}.")
    targets = []
    replied = message.reply_to_message
    if replied and replied.from_user and replied.from_user.id != user.id:
        targets.append(replied.from_user)
    for entity in message.entities or []:
        if len(targets) >= 4:
            break
        if entity.type == enums.MessageEntityType.TEXT_MENTION and entity.user:
            target = entity.user
        elif entity.type == enums.MessageEntityType.MENTION:
            try:
                target = await app.get_users(text[entity.offset:entity.offset + entity.length])
            except Exception:
                continue
        else:
            continue
        if target.id != user.id and all(x.id != target.id for x in targets):
            targets.append(target)
    for target in targets:
        doc = await _afk.find_one({"_id": target.id})
        if not doc:
            continue
        away = _duration(time.time() - doc.get("since", time.time()))
        reason = f"\nReason: <i>{_safe(doc.get('reason'))}</i>" if doc.get("reason") else ""
        await message.reply_text(
            f"💤 {user_mention(target)} is AFK for {away}.{reason}",
            disable_web_page_preview=True,
        )


@app.on_message(filters.command("karma") & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def karma_toggle(_, message):
    if len(message.command) != 2 or message.command[1].lower() not in ("on", "off"):
        return await message.reply_text("Usage: /karma on or /karma off (group admins only).")
    enabled = message.command[1].lower() == "on"
    await _settings.update_one(
        {"_id": message.chat.id}, {"$set": {"karma_enabled": enabled}}, upsert=True
    )
    await message.reply_text("Karma is now enabled." if enabled else "Karma is now disabled.")


@app.on_message(
    filters.group & filters.reply & filters.text & ~filters.bot & ~filters.via_bot
    & filters.regex(r"(?i)(👍|👎|❤️|💖|💕|💔|\+\+|--|\+1|(?<!\w)-1(?!\w))"),
    group=3,
)
async def karma_vote(_, message):
    if not await _is_karma_enabled(message.chat.id):
        return
    actor = message.from_user
    target = message.reply_to_message.from_user
    if not actor or not target:
        return
    if actor.id == target.id:
        return await message.reply_text("You cannot change your own karma.")
    if target.id == app.owner:
        return await message.reply_text("The bot owner's karma is protected.")
    positive = bool(re.search(r"(👍|❤️|💖|💕|\+\+|\+1)", message.text or ""))
    delta = 1 if positive else -1
    await _karma.update_one(
        {"chat_id": message.chat.id, "user_id": target.id},
        {"$inc": {"score": delta}, "$set": {"name": target.first_name or "User"}},
        upsert=True,
    )
    doc = await _karma.find_one({"chat_id": message.chat.id, "user_id": target.id}) or {}
    await message.reply_text(
        f"{'⬆️' if delta > 0 else '⬇️'} {user_mention(target)} karma: <b>{doc.get('score', 0)}</b>"
    )


@app.on_message(filters.command("karmastat") & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def karma_stats(_, message):
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user
        doc = await _karma.find_one({"chat_id": message.chat.id, "user_id": target.id}) or {}
        return await message.reply_text(f"{user_mention(target)} has <b>{doc.get('score', 0)}</b> karma.")
    cursor = _karma.find({"chat_id": message.chat.id}).sort("score", -1).limit(10)
    rows = []
    async for doc in cursor:
        rows.append(f"• <code>{doc.get('user_id')}</code> — <b>{doc.get('score', 0)}</b>")
    await message.reply_text("<b>🏆 Group karma leaderboard</b>\n" + ("\n".join(rows) if rows else "No karma records yet."))


async def _tag_worker(chat_id, command_message, members):
    sent = 0
    cancelled = False
    try:
        for start in range(0, len(members), 5):
            if chat_id not in _tag_tasks:
                break
            chunk = members[start:start + 5]
            mentions = " ".join(user_mention(uid, name) for uid, name in chunk)
            while True:
                try:
                    await app.send_message(chat_id, f"📣 {mentions}", disable_web_page_preview=True)
                    sent += len(chunk)
                    break
                except errors.FloodWait as exc:
                    wait_seconds = max(1, int(exc.value))
                    logger.warning(
                        "Tag-all FloodWait in %s; retrying the same batch after %ss",
                        chat_id,
                        wait_seconds,
                    )
                    await asyncio.sleep(wait_seconds)
            await asyncio.sleep(3)
    except asyncio.CancelledError:
        cancelled = True
        raise
    except Exception as exc:
        logger.warning("Tag-all failed in %s: %s", chat_id, exc)
    finally:
        _tag_tasks.pop(chat_id, None)
        if not cancelled:
            try:
                await app.send_message(chat_id, f"Tagging finished. {sent} members mentioned.")
            except Exception:
                pass


@app.on_message(filters.command(["tagall", "all", "utag", "tag"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def tagall_command(_, message):
    chat_id = message.chat.id
    if len(message.command) < 2 or message.command[1].lower() != "confirm":
        return await message.reply_text(
            "This mentions group members in batches (maximum 500).\n"
            "To confirm, send <code>/tagall confirm</code>. Use /tagstop to cancel."
        )
    if chat_id in _tag_tasks:
        return await message.reply_text("A tagging task is already running. Use /tagstop first.")
    members = []
    async for member in app.get_chat_members(chat_id):
        if member.user and not member.user.is_bot and not member.user.is_deleted:
            members.append((member.user.id, member.user.first_name or "Member"))
        if len(members) >= MAX_TAGALL_MEMBERS:
            break
    if not members:
        return await message.reply_text("No mentionable members were found.")
    task = asyncio.create_task(_tag_worker(chat_id, message, members))
    _tag_tasks[chat_id] = task
    await message.reply_text(f"Starting a controlled tag of {len(members)} members. Use /tagstop to cancel.")


@app.on_message(filters.command(["tagstop", "cancel"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def tagstop_command(_, message):
    task = _tag_tasks.pop(message.chat.id, None)
    if task and not task.done():
        task.cancel()
        return await message.reply_text("Tagging cancelled.")
    await message.reply_text("There is no active tagging task.")


@app.on_message(filters.command("vctag") & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def vctag_command(_, message):
    if not await db.get_call(message.chat.id):
        return await message.reply_text("There is no active voice chat.")
    try:
        # Voice-chat participants are exposed by the assigned Pyrogram/Kurigram
        # assistant client, not by the PyTgCalls streaming client.
        client = await db.get_client(message.chat.id)
        if client is None:
            raise RuntimeError("No started assistant client is assigned to this group.")
        users = []
        async for participant in client.get_call_members(message.chat.id):
            user = getattr(participant, "chat", None)
            if (
                user
                and getattr(user, "id", None)
                and not getattr(user, "is_bot", False)
                and not getattr(user, "is_deleted", False)
            ):
                users.append(user)
                if len(users) >= 25:
                    break
    except Exception as exc:
        logger.warning("VC tag failed in %s: %s", message.chat.id, exc)
        return await message.reply_text("Could not retrieve voice-chat participants.")
    if not users:
        return await message.reply_text("No voice-chat participants found.")
    text = "🎙 <b>Voice chat participants</b>\n" + " ".join(user_mention(u) for u in users)
    await message.reply_text(text, disable_web_page_preview=True)


@app.on_message(filters.command("welcome") & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def welcome_toggle(_, message):
    value = message.command[1].lower() if len(message.command) > 1 else "status"
    if value not in ("on", "off", "status"):
        return await message.reply_text(
            "Usage: /welcome on, /welcome off or /welcome status (group admins only)."
        )
    if value != "status":
        await _settings.update_one(
            {"_id": message.chat.id},
            {"$set": {"welcome_enabled": value == "on"}},
            upsert=True,
        )
    doc = await _settings.find_one({"_id": message.chat.id}) or {}
    enabled = bool(doc.get("welcome_enabled", True))
    await message.reply_text(
        "Welcome cards are enabled." if enabled else "Welcome cards are disabled."
    )


@app.on_message(filters.new_chat_members & filters.group, group=6)
async def welcome_new_members(_, message):
    doc = await _settings.find_one({"_id": message.chat.id}) or {}
    if not doc.get("welcome_enabled", True):
        return
    for member in message.new_chat_members or []:
        if member.is_bot:
            continue
        group_name = _safe(message.chat.title or "this group")
        mention = user_mention(member)
        card = (
            "<blockquote><h2>✦ WELCOME TO THE GROUP ✦</h2>"
            f"<p>Welcome, {mention}!</p>"
            f"<p>You are now part of <b>{group_name}</b>.</p>"
            "<hr/><p>♫ Powered by <b>˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪</b></p>"
            "<p>Start music with <code>/play song name</code>.</p></blockquote>"
        )
        media = None
        if config.START_IMG:
            try:
                media = [types.InputRichMessageMedia(
                    id=f"member_welcome_{member.id}",
                    media=types.InputMediaPhoto(media=config.START_IMG),
                )]
            except Exception as exc:
                logger.warning("Could not prepare welcome artwork: %s", exc)
        try:
            await buttons.rich_reply(
                message,
                card,
                reply_markup=buttons.start_key(await lang.get_lang(message.chat.id), False),
                expandable=False,
                native_buttons=True,
                media=media,
                fallback=True,
            )
        except Exception as exc:
            logger.warning("Welcome card failed in %s: %s", message.chat.id, exc)
            await message.reply_text(
                f"Welcome {user_mention(member)} to {group_name}! Use /play song name."
            )


@app.on_message(filters.command(["givelink"]) & filters.group & ~app.bl_users)
@lang.language()
@admin_check
async def give_link(_, message):
    try:
        invite = await app.create_chat_invite_link(message.chat.id)
        link = invite.invite_link
    except errors.ChatAdminRequired:
        return await message.reply_text("I need permission to invite users via link.")
    except Exception as exc:
        logger.warning("givelink failed: %s", exc)
        return await message.reply_text("Could not create an invite link. Check my admin permissions.")
    await message.reply_text(f"🔗 Group invite link: {link}", disable_web_page_preview=True)


@app.on_message(filters.command(["getlink", "invitelink"]) & filters.user(app.owner))
async def get_link(_, message):
    if len(message.command) != 2:
        return await message.reply_text("Usage: /getlink CHAT_ID")
    try:
        chat = await app.get_chat(int(message.command[1]))
        invite = await app.create_chat_invite_link(chat.id)
        link = invite.invite_link
    except Exception as exc:
        logger.warning("getlink failed: %s", exc)
        return await message.reply_text("Could not fetch that chat or create its invite link.")
    body = (
        f"id: {chat.id}\ntype: {chat.type}\ntitle: {chat.title or '—'}\n"
        f"members_count: {getattr(chat, 'members_count', None)}\n"
        f"invite_link: {link or 'unavailable'}"
    )
    buf = BytesIO(body.encode("utf-8"))
    buf.name = f"group_{chat.id}.txt"
    try:
        await message.reply_document(buf, caption=f"Group details for {chat.title or chat.id}")
    finally:
        buf.close()


def _font(size):
    for path in ("anony/helpers/Raleway-Bold.ttf", "anony/helpers/Inter-Light.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _render_meme(data, caption):
    with Image.open(BytesIO(data)) as source:
        image = source.convert("RGB")
    width, height = image.size
    if width < 1 or height < 1 or width * height > 20_000_000:
        raise ValueError("Image dimensions are not supported.")
    top, sep, bottom = caption.partition(";")
    draw = ImageDraw.Draw(image)
    font = _font(max(16, min(64, width // 10)))
    def lines(value):
        return textwrap.wrap(value, width=max(12, width // max(12, font.size // 2)))[:5]
    def paint(value, y, reverse=False):
        items = lines(value)
        if reverse:
            items = list(reversed(items))
        for line in items:
            box = draw.textbbox((0, 0), line, font=font, stroke_width=3)
            x = (width - (box[2] - box[0])) // 2
            y -= (box[3] - box[1]) + 8 if reverse else 0
            draw.text((x, y), line, font=font, fill="white", stroke_width=3, stroke_fill="black")
            if not reverse:
                y += (box[3] - box[1]) + 8
        return y
    paint(top.strip(), max(8, int(height * .04)))
    if sep and bottom.strip():
        paint(bottom.strip(), max(8, height - int(height * .06)), True)
    out = BytesIO()
    out.name = "zeborax-meme.webp"
    image.save(out, "WEBP", quality=90)
    out.seek(0)
    return out


@app.on_message(filters.command("mmf") & ~app.bl_users)
async def memify_command(_, message):
    reply = message.reply_to_message
    if not reply or not (reply.photo or reply.sticker or reply.document):
        return await message.reply_text("Reply to a static image/photo with /mmf TOP TEXT; BOTTOM TEXT.")
    if not len(message.command) > 1:
        return await message.reply_text("Usage: reply to an image with /mmf TOP TEXT; BOTTOM TEXT.")
    if reply.sticker and (reply.sticker.is_animated or reply.sticker.is_video):
        return await message.reply_text("Animated and video stickers are not supported.")
    status = await message.reply_text("Creating meme…")
    source = result = None
    try:
        source = await app.download_media(reply, in_memory=True)
        result = await asyncio.to_thread(_render_meme, bytes(source.getbuffer()), message.text.split(None, 1)[1])
        await message.reply_document(result)
        await status.delete()
    except Exception as exc:
        logger.warning("Meme render failed: %s", exc)
        await status.edit_text("Could not create the meme. Try a smaller static image.")
    finally:
        if source:
            source.close()
        if result:
            result.close()


@app.on_message(filters.command("write") & ~app.bl_users)
async def handwriting_command(_, message):
    reply = message.reply_to_message
    text = (reply.text or reply.caption) if reply else (message.text.split(None, 1)[1] if len(message.command) > 1 else "")
    text = (text or "").strip()[:256]
    if not text:
        return await message.reply_text("Usage: /write TEXT or reply to a text message with /write.")
    status = await message.reply_text("Rendering handwriting image…")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                "https://apis.xditya.me/write",
                params={"text": text},
                timeout=aiohttp.ClientTimeout(total=30),
            ) as response:
                data = await response.read() if response.status == 200 else b""
        if not data.startswith((b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF")):
            return await status.edit_text("Handwriting service is unavailable right now.")
        image = BytesIO(data)
        image.name = "handwriting.png"
        await message.reply_photo(image, caption="Handwriting conversion")
        await status.delete()
        image.close()
    except Exception as exc:
        logger.warning("Handwriting conversion failed: %s", exc)
        await status.edit_text("Could not convert the text to handwriting.")


async def _translate_text(text, source, destination):
    params = {"client": "gtx", "sl": source, "tl": destination, "dt": "t", "q": text[:2000]}
    async with aiohttp.ClientSession() as session:
        async with session.get(
            "https://translate.googleapis.com/translate_a/single",
            params=params,
            timeout=aiohttp.ClientTimeout(total=20),
        ) as response:
            if response.status != 200:
                return None
            data = await response.json()
    try:
        return "".join(part[0] for part in data[0] if part and part[0]), data[2] or source
    except (IndexError, TypeError):
        return None


@app.on_message(filters.command(["tr", "trt"]) & ~app.bl_users)
async def translate_command(_, message):
    reply = message.reply_to_message
    text = (reply.text or reply.caption) if reply else ""
    if not text:
        return await message.reply_text("Reply to a text message with /tr [language], e.g. /tr hi or /tr ja.")
    source, destination = "auto", "en"
    if len(message.command) > 1:
        arg = message.command[1].lower()
        if "//" in arg:
            source, destination = (arg.split("//", 1) + ["en"])[:2]
            source = source or "auto"
        else:
            destination = arg
    try:
        result = await _translate_text(text, source, destination)
    except Exception as exc:
        logger.warning("Translation failed: %s", exc)
        result = None
    if not result:
        return await message.reply_text("Translation service failed. Please try again later.")
    translated, detected = result
    await message.reply_text(
        f"🌐 <b>Translation</b> ({_safe(detected)} → {_safe(destination)})\n"
        f"<blockquote>{_safe(translated)}</blockquote>",
        disable_web_page_preview=True,
    )


@app.on_message(filters.command("upscale") & ~filters.forwarded & ~app.bl_users, group=11)
async def upscale_command(_, message):
    reply = message.reply_to_message
    if not reply or not reply.photo:
        return await message.reply_text("Reply to a photo with /upscale. This uses local 2× high-quality resizing, not AI restoration.")
    status = await message.reply_text("Enhancing image at 2× resolution…")
    source = result = None
    try:
        source = await app.download_media(reply, in_memory=True)
        def render(data):
            with Image.open(BytesIO(data)) as image:
                image = image.convert("RGB")
                width, height = image.size
                if width * height > 12_000_000:
                    raise ValueError("Image is too large.")
                resized = image.resize((min(width * 2, 4096), min(height * 2, 4096)), Image.Resampling.LANCZOS)
                resized = ImageEnhance.Sharpness(resized).enhance(1.15)
                out = BytesIO()
                out.name = "zeborax-upscaled.png"
                resized.save(out, "PNG", optimize=True)
                out.seek(0)
                return out
        result = await asyncio.to_thread(render, bytes(source.getbuffer()))
        await message.reply_document(result, caption="2× Lanczos resize with light sharpening (not AI restoration).")
        await status.delete()
    except Exception as exc:
        logger.warning("Upscale failed: %s", exc)
        await status.edit_text("Could not enhance this image. Try a smaller photo.")
    finally:
        if source:
            source.close()
        if result:
            result.close()
