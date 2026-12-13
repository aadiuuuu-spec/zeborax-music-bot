# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# Telegram Business Center — fixed, rule-based automation only.

from datetime import datetime, timezone
import html
from pyrogram import enums, filters, types

from anony import app, db, logger
from anony.helpers import buttons


DEFAULT_REPLY = "Thanks for your message! I'll get back to you as soon as possible."
PANEL_TEXT = (
    "<h2>💼 ZEBORAX BUSINESS</h2>"
    "<p>Customer replies &amp; business tools</p>"
    "<blockquote>Choose a setting or open a tool below.</blockquote>"
)


def _keyboard(data: dict):
    def toggle(label: str, field: str, key: str):
        enabled = bool(data.get(field))
        return types.InlineKeyboardButton(
            f"{'🟢' if enabled else '⚪'} {label}: {'ON' if enabled else 'OFF'}",
            callback_data=f"biz:toggle:{key}",
            style=enums.ButtonStyle.SUCCESS if enabled else enums.ButtonStyle.DEFAULT,
        )

    return types.InlineKeyboardMarkup([
        [toggle("Auto Reply", "autoreply_enabled", "autoreply"),
         toggle("Greeting", "greeting_enabled", "greeting")],
        [toggle("Away Message", "away_enabled", "away"),
         toggle("Working Hours", "hours_enabled", "hours")],
        [types.InlineKeyboardButton("🧩 Keyword Rules", callback_data="biz:rules", style=enums.ButtonStyle.PRIMARY),
         types.InlineKeyboardButton("⚡ Quick Replies", callback_data="biz:quick", style=enums.ButtonStyle.PRIMARY)],
        [types.InlineKeyboardButton("👥 Customers", callback_data="biz:customers", style=enums.ButtonStyle.SUCCESS),
         types.InlineKeyboardButton("📊 Analytics", callback_data="biz:stats", style=enums.ButtonStyle.SUCCESS)],
        [types.InlineKeyboardButton("📖 Setup Guide", callback_data="biz:guide", style=enums.ButtonStyle.PRIMARY),
         types.InlineKeyboardButton("↻ Refresh", callback_data="biz:open")],
    ])


def _status(data: dict) -> str:
    active = sum(bool(data.get(key)) for key in (
        "autoreply_enabled", "greeting_enabled", "away_enabled", "hours_enabled"
    ))
    return f"<p><b>{active}/4</b> automations enabled</p>"


async def _show_panel(message, user_id: int, edit: bool = False):
    data = await db.get_business_data(user_id)
    body = PANEL_TEXT + _status(data)
    if edit:
        return await buttons.rich_edit(message, body, reply_markup=_keyboard(data))
    return await buttons.rich_reply(message, body, reply_markup=_keyboard(data))


@app.on_business_connection()
async def _business_connection(_, connection: types.BusinessConnection):
    logger.info("Telegram Business connection %s.", "enabled" if connection.is_enabled else "disabled")


@app.on_message(filters.command(["business", "biz"]) & filters.private & ~app.bl_users)
async def _business_center(_, message: types.Message):
    if message.from_user:
        await _show_panel(message, message.from_user.id)


@app.on_callback_query(filters.regex(r"^biz:"))
async def _business_panel_callback(_, query: types.CallbackQuery):
    if not query.from_user or not query.message:
        return await query.answer()
    if query.message.chat.type != enums.ChatType.PRIVATE or query.message.chat.id != query.from_user.id:
        return await query.answer("Open your own Business Center with /business.", show_alert=True)
    user_id = query.from_user.id
    action = query.data.split(":")[1:]
    data = await db.get_business_data(user_id)
    if action[0] == "toggle" and len(action) == 2:
        field = {"autoreply": "autoreply_enabled", "greeting": "greeting_enabled",
                 "away": "away_enabled", "hours": "hours_enabled"}.get(action[1])
        if not field:
            return await query.answer("Unknown setting.", show_alert=True)
        await db.update_business_data(user_id, {field: not bool(data.get(field, False))})
        await query.answer("Setting updated.")
        return await _show_panel(query.message, user_id, edit=True)

    pages = {
        "rules": (
            "<h3>🧩 KEYWORD RULES</h3>"
            "<p>Auto-send a saved reply when a customer message contains a matching word or phrase.</p>"
            "<blockquote><b>ADD RULE</b><br/><code>/bizrule price | Our price list is ...</code></blockquote>"
            "<p><code>/bizrules</code> — view rules<br/><code>/bizdelrule ID</code> — remove a rule</p>"
            "<i>First matching rule wins. Matching ignores uppercase/lowercase.</i>"
        ),
        "quick": (
            "<h3>⚡ QUICK REPLIES</h3>"
            "<p>Save reusable messages. They are sent manually, not automatically.</p>"
            "<blockquote><b>SAVE</b><br/><code>/bizquick thanks | Thanks for contacting us!</code></blockquote>"
            "<p><code>/bizquicks</code> — list shortcuts<br/>"
            "<code>/bizsend CHAT_ID shortcut:thanks</code> — send one</p>"
        ),
        "customers": (
            "<h3>👥 CUSTOMER TOOLS</h3>"
            "<p>Keep simple notes and labels for chats received through your connected Business account.</p>"
            "<blockquote><code>/bizchats</code> — recent chat IDs<br/>"
            "<code>/biznote CHAT_ID Follow up</code> — private note<br/>"
            "<code>/bizlabel CHAT_ID Regular</code> — add a label</blockquote>"
            "<p><code>/bizexclude CHAT_ID</code> — pause automation for a chat<br/>"
            "<code>/bizinclude CHAT_ID</code> — allow it again</p>"
        ),
        "stats": (
            "<h3>📊 BUSINESS ANALYTICS</h3>"
            "<p>View activity recorded by ZeboraX for your connected Business chats.</p>"
            "<blockquote>Incoming messages<br/>Automatic replies sent<br/>Keyword-rule matches<br/>Recent customer chats tracked</blockquote>"
            "<code>/bizstats</code> — refresh the totals"
            "<p><i>These are bot-recorded counts, not Telegram-wide analytics.</i></p>"
        ),
        "guide": (
            "<h3>📖 BUSINESS COMMAND GUIDE</h3>"
            "<p><b>01 · GET STARTED</b></p>"
            "<blockquote><code>/business</code> — open the Business Center dashboard.<br/>"
            "<code>/autoreply on</code> — enable the default fixed auto-reply.<br/>"
            "<code>/autoreply off</code> — pause the default auto-reply.<br/>"
            "<code>/setreply your message</code> — save the message used by Auto Reply.<br/>"
            "<code>/resetreply</code> — restore the default reply text.</blockquote>"
            "<p><b>02 · AUTOMATIONS</b></p>"
            "<blockquote><code>/bizgreeting message</code> — save and enable a one-time greeting for a new customer chat.<br/>"
            "<code>/bizaway message</code> — save and enable your away response.<br/>"
            "<code>/bizhours 09:00-18:00</code> — set working hours in UTC; outside this window the Away response can be sent.<br/>"
            "<code>/bizhours off</code> — disable the working-hours check.<br/>"
            "<code>/bizrule keyword | reply</code> — add a keyword rule. Example: <code>/bizrule price | Our prices start at...</code><br/>"
            "<code>/bizrules</code> — list saved keyword rules and their IDs.<br/>"
            "<code>/bizdelrule ID</code> — delete the rule with that ID.</blockquote>"
            "<p><b>03 · QUICK REPLIES &amp; CUSTOMER RECORDS</b></p>"
            "<blockquote><code>/bizquick name | message</code> — save a reusable manual reply. Example: <code>/bizquick thanks | Thanks for contacting us!</code><br/>"
            "<code>/bizquicks</code> — view saved quick replies.<br/>"
            "<code>/bizchats</code> — show recently recorded customer chat IDs.<br/>"
            "<code>/biznote CHAT_ID note</code> — save a private note for a customer.<br/>"
            "<code>/bizlabel CHAT_ID label</code> — save or replace that customer's label.</blockquote>"
            "<p><b>04 · AUTOMATION CONTROL</b></p>"
            "<blockquote><code>/bizexclude CHAT_ID</code> — stop automated replies for that customer.<br/>"
            "<code>/bizinclude CHAT_ID</code> — remove the exclusion and allow automation again.</blockquote>"
            "<p><b>05 · MANUAL SENDING &amp; REPORTS</b></p>"
            "<blockquote><code>/bizsend CHAT_ID your message</code> — send a custom message through your connected Business account.<br/>"
            "<code>/bizsend CHAT_ID shortcut:name</code> — send a saved quick reply, e.g. <code>/bizsend 123456789 shortcut:thanks</code>.<br/>"
            "<code>/bizstats</code> — view incoming messages, sent auto-replies, keyword matches and tracked chats.</blockquote>"
            "<p><b>HOW AUTOMATION PRIORITY WORKS</b></p>"
            "<blockquote>Keyword rule → Away response (outside enabled working hours) → first-chat Greeting → default Auto Reply. The first applicable response is used.</blockquote>"
            "<i>Setup note: connect Telegram Business to ZeboraX and grant reply permission. Commands and replies are fixed-text tools, not an AI chatbot. Working hours use UTC; analytics show counts recorded by this bot.</i>"
        ),
    }
    if action[0] in pages:
        kb = types.InlineKeyboardMarkup([[
            types.InlineKeyboardButton("‹ Dashboard", callback_data="biz:open", style=enums.ButtonStyle.PRIMARY),
            types.InlineKeyboardButton("↻ Refresh", callback_data=f"biz:{action[0]}")
        ]])
        await query.answer()
        return await buttons.rich_edit(query.message, pages[action[0]], reply_markup=kb)
    if action[0] == "open":
        await query.answer()
        return await _show_panel(query.message, user_id, edit=True)
    await query.answer()


@app.on_message(filters.command("autoreply") & filters.private & ~app.bl_users)
async def _autoreply_settings(_, message: types.Message):
    if not message.from_user:
        return
    args = message.command[1:]
    if not args:
        return await _show_panel(message, message.from_user.id)
    action = args[0].lower()
    if action not in {"on", "off"}:
        return await message.reply_text("Use <code>/autoreply on</code> or <code>/autoreply off</code>.")
    await db.update_business_data(message.from_user.id, {"autoreply_enabled": action == "on"})
    await message.reply_text(f"Auto Reply {'enabled 🟢' if action == 'on' else 'disabled ⚪'}.")


@app.on_message(filters.command("setreply") & filters.private & ~app.bl_users)
async def _set_business_reply(_, message: types.Message):
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        return await message.reply_text("Usage: <code>/setreply your fixed reply</code>")
    if len(parts[1]) > 3500:
        return await message.reply_text("Keep the reply under 3500 characters.")
    await db.update_business_data(message.from_user.id, {"autoreply_text": parts[1].strip()})
    await message.reply_text("✦ Fixed auto-reply text saved.")


@app.on_message(filters.command("resetreply") & filters.private & ~app.bl_users)
async def _reset_business_reply(_, message: types.Message):
    if message.from_user:
        await db.update_business_data(message.from_user.id, {"autoreply_text": DEFAULT_REPLY})
        await message.reply_text("Default auto-reply restored.")


@app.on_message(filters.command("bizgreeting") & filters.private & ~app.bl_users)
async def _biz_greeting(_, message: types.Message):
    if not message.from_user:
        return
    value = (message.text or "").partition(" ")[2].strip()
    if not value:
        return await message.reply_text("Usage: <code>/bizgreeting your greeting message</code>")
    await db.update_business_data(message.from_user.id, {"greeting_text": value, "greeting_enabled": True})
    await message.reply_text("Greeting saved and enabled.")


@app.on_message(filters.command("bizaway") & filters.private & ~app.bl_users)
async def _biz_away(_, message: types.Message):
    if not message.from_user:
        return
    value = (message.text or "").partition(" ")[2].strip()
    if not value:
        return await message.reply_text("Usage: <code>/bizaway your away message</code>")
    await db.update_business_data(message.from_user.id, {"away_text": value, "away_enabled": True})
    await message.reply_text("Away message saved and enabled.")


@app.on_message(filters.command("bizhours") & filters.private & ~app.bl_users)
async def _biz_hours(_, message: types.Message):
    if not message.from_user:
        return
    value = (message.text or "").partition(" ")[2].strip()
    if value.lower() == "off":
        await db.update_business_data(message.from_user.id, {"hours_enabled": False})
        return await message.reply_text("Working-hours check disabled.")
    try:
        start, end = value.split("-", 1)
        datetime.strptime(start.strip(), "%H:%M")
        datetime.strptime(end.strip(), "%H:%M")
    except (ValueError, TypeError):
        return await message.reply_text("Use UTC time: <code>/bizhours 09:00-18:00</code> or <code>/bizhours off</code>.")
    await db.update_business_data(message.from_user.id, {"hours": [start.strip(), end.strip()], "hours_enabled": True})
    await message.reply_text("Working hours saved (UTC). Away message will be used outside this window.")


@app.on_message(filters.command("bizrule") & filters.private & ~app.bl_users)
async def _biz_add_rule(_, message: types.Message):
    if not message.from_user:
        return
    raw = (message.text or "").partition(" ")[2]
    if "|" not in raw:
        return await message.reply_text("Usage: <code>/bizrule price | Our price list is ...</code>")
    keyword, reply = [part.strip() for part in raw.split("|", 1)]
    if not keyword or not reply or len(keyword) > 64 or len(reply) > 3500:
        return await message.reply_text("Keyword/reply is empty or too long.")
    rule_id = await db.add_business_rule(message.from_user.id, keyword, reply)
    await message.reply_text(f"🧩 Rule #{rule_id} saved. Matching is case-insensitive.")


@app.on_message(filters.command("bizrules") & filters.private & ~app.bl_users)
async def _biz_list_rules(_, message: types.Message):
    if not message.from_user:
        return
    data = await db.get_business_data(message.from_user.id)
    rules = data.get("rules", [])
    if not rules:
        return await message.reply_text("No keyword rules yet. Add one with <code>/bizrule keyword | reply</code>.")
    lines = [f"<code>{int(x['id'])}</code> · <b>{html.escape(str(x['keyword']))}</b> → {html.escape(str(x['reply'])[:100])}" for x in rules[:30]]
    await message.reply_text("<b>🧩 YOUR KEYWORD RULES</b>\n" + "\n".join(lines))


@app.on_message(filters.command("bizdelrule") & filters.private & ~app.bl_users)
async def _biz_del_rule(_, message: types.Message):
    if not message.from_user:
        return
    try:
        rule_id = int(message.command[1])
    except (IndexError, ValueError):
        return await message.reply_text("Usage: <code>/bizdelrule ID</code>")
    removed = await db.remove_business_rule(message.from_user.id, rule_id)
    await message.reply_text("Rule removed." if removed else "Rule ID not found.")


@app.on_message(filters.command("bizquick") & filters.private & ~app.bl_users)
async def _biz_quick_add(_, message: types.Message):
    if not message.from_user:
        return
    raw = (message.text or "").partition(" ")[2]
    if "|" not in raw:
        return await message.reply_text("Usage: <code>/bizquick thanks | Thank you for reaching out!</code>")
    name, text = [x.strip() for x in raw.split("|", 1)]
    if not name or not text or len(name) > 32 or len(text) > 3500:
        return await message.reply_text("Shortcut or message is invalid/too long.")
    data = await db.get_business_data(message.from_user.id)
    quick = list(data.get("quick_replies", []))
    quick = [x for x in quick if x.get("name") != name.lower()]
    quick.append({"name": name.lower(), "text": text})
    await db.update_business_data(message.from_user.id, {"quick_replies": quick})
    await message.reply_text(f"Quick reply <code>{name}</code> saved.")


@app.on_message(filters.command("bizquicks") & filters.private & ~app.bl_users)
async def _biz_quick_list(_, message: types.Message):
    if not message.from_user:
        return
    data = await db.get_business_data(message.from_user.id)
    quick = data.get("quick_replies", [])
    if not quick:
        return await message.reply_text("No quick replies saved. Use <code>/bizquick shortcut | message</code>.")
    await message.reply_text("<b>⚡ QUICK REPLIES</b>\n" + "\n".join(f"<code>{x['name']}</code> — {x['text'][:120]}" for x in quick[:30]))


@app.on_message(filters.command("bizchats") & filters.private & ~app.bl_users)
async def _biz_chats(_, message: types.Message):
    if not message.from_user:
        return
    data = await db.get_business_data(message.from_user.id)
    chats = data.get("recent_chats", [])
    if not chats:
        return await message.reply_text("No customer chats recorded yet.")
    await message.reply_text("<b>👥 RECENT CUSTOMER CHATS</b>\n" + "\n".join(f"<code>{x}</code>" for x in chats[-30:]))


@app.on_message(filters.command("biznote") & filters.private & ~app.bl_users)
async def _biz_note(_, message: types.Message):
    if not message.from_user:
        return
    try:
        chat_id = int(message.command[1])
        note = (message.text or "").split(maxsplit=2)[2].strip()
    except (IndexError, ValueError):
        return await message.reply_text("Usage: <code>/biznote CHAT_ID your private note</code>")
    data = await db.get_business_data(message.from_user.id)
    notes = dict(data.get("customer_notes", {}))
    notes[str(chat_id)] = note[:500]
    await db.update_business_data(message.from_user.id, {"customer_notes": notes})
    await message.reply_text("Private customer note saved.")


@app.on_message(filters.command("bizlabel") & filters.private & ~app.bl_users)
async def _biz_label(_, message: types.Message):
    if not message.from_user:
        return
    try:
        chat_id = int(message.command[1])
        label = message.command[2].strip()[:40]
    except (IndexError, ValueError):
        return await message.reply_text("Usage: <code>/bizlabel CHAT_ID label</code>")
    data = await db.get_business_data(message.from_user.id)
    labels = dict(data.get("customer_labels", {}))
    labels[str(chat_id)] = label
    await db.update_business_data(message.from_user.id, {"customer_labels": labels})
    await message.reply_text("Customer label saved.")


@app.on_message(filters.command("bizexclude") & filters.private & ~app.bl_users)
async def _biz_exclude(_, message: types.Message):
    if not message.from_user:
        return
    try:
        chat_id = int(message.command[1])
    except (IndexError, ValueError):
        return await message.reply_text("Usage: <code>/bizexclude CHAT_ID</code>")
    data = await db.get_business_data(message.from_user.id)
    excluded = set(data.get("excluded_chats", []))
    excluded.add(chat_id)
    await db.update_business_data(message.from_user.id, {"excluded_chats": list(excluded)})
    await message.reply_text("Automation excluded for this customer.")


@app.on_message(filters.command("bizinclude") & filters.private & ~app.bl_users)
async def _biz_include(_, message: types.Message):
    if not message.from_user:
        return
    try:
        chat_id = int(message.command[1])
    except (IndexError, ValueError):
        return await message.reply_text("Usage: <code>/bizinclude CHAT_ID</code>")
    data = await db.get_business_data(message.from_user.id)
    excluded = [x for x in data.get("excluded_chats", []) if x != chat_id]
    await db.update_business_data(message.from_user.id, {"excluded_chats": excluded})
    await message.reply_text("Automation restored for this customer.")


@app.on_message(filters.command("bizstats") & filters.private & ~app.bl_users)
async def _biz_stats(_, message: types.Message):
    if not message.from_user:
        return
    data = await db.get_business_data(message.from_user.id)
    await message.reply_text(
        "<b>📊 BUSINESS ANALYTICS</b>\n"
        f"Incoming messages: <b>{data.get('incoming_count', 0)}</b>\n"
        f"Auto replies sent: <b>{data.get('reply_count', 0)}</b>\n"
        f"Keyword matches: <b>{data.get('rule_match_count', 0)}</b>\n"
        f"Customer chats tracked: <b>{len(data.get('recent_chats', []))}</b>"
    )


@app.on_message(filters.command("bizsend") & filters.private & ~app.bl_users)
async def _biz_send(_, message: types.Message):
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3:
        return await message.reply_text("Usage: <code>/bizsend CHAT_ID text</code> or <code>/bizsend CHAT_ID shortcut:name</code>")
    try:
        chat_id = int(parts[1])
    except ValueError:
        return await message.reply_text("CHAT_ID must be a number.")
    text = parts[2]
    data = await db.get_business_data(message.from_user.id)
    if text.startswith("shortcut:"):
        name = text.split(":", 1)[1].lower()
        quick = next((x for x in data.get("quick_replies", []) if x.get("name") == name), None)
        if not quick:
            return await message.reply_text("Quick reply not found.")
        text = quick["text"]
    connection_id = data.get("connection_id")
    if not connection_id:
        return await message.reply_text("No active Business connection is recorded.")
    try:
        await app.send_message(chat_id, text, business_connection_id=connection_id, parse_mode=enums.ParseMode.DISABLED)
        await message.reply_text("Message sent through your connected Business account.")
    except Exception as exc:
        logger.warning("Business manual send failed: %s", type(exc).__name__)
        await message.reply_text("Could not send. Check the Business connection and its reply permission.")


@app.on_business_message()
async def _business_autoreply(_, message: types.Message):
    connection_id = message.business_connection_id
    if not connection_id or message.outgoing or not message.from_user or message.chat.type != enums.ChatType.PRIVATE:
        return
    if (message.text and message.text.lstrip().startswith("/")) or (message.caption and message.caption.lstrip().startswith("/")):
        return
    try:
        connection = await app.get_business_connection(connection_id)
        if not connection.is_enabled or not connection.rights or not connection.rights.can_reply:
            return
        owner_id = connection.user.id
        if message.from_user.id == owner_id:
            return
        data = await db.get_business_data(owner_id)
        chat_id = message.chat.id
        if chat_id in data.get("excluded_chats", []):
            return

        recent = list(data.get("recent_chats", []))
        if chat_id in recent:
            recent.remove(chat_id)
        recent.append(chat_id)
        await db.update_business_data(owner_id, {
            "connection_id": connection_id,
            "recent_chats": recent[-100:],
            "incoming_count": int(data.get("incoming_count", 0)) + 1,
        })

        body = (message.text or message.caption or "").lower()
        reply = None
        matched_rule = False
        for rule in data.get("rules", []):
            if rule.get("keyword") and rule["keyword"].lower() in body:
                reply = rule.get("reply")
                matched_rule = True
                break

        now = datetime.now(timezone.utc).strftime("%H:%M")
        hours = data.get("hours", ["09:00", "18:00"])
        in_hours = hours[0] <= now <= hours[1] if len(hours) == 2 and hours[0] <= hours[1] else (now >= hours[0] or now <= hours[1])
        if not reply and data.get("hours_enabled") and not in_hours and data.get("away_enabled"):
            reply = data.get("away_text", "I'm currently away. I'll reply when I'm back.")
        if not reply and data.get("greeting_enabled") and chat_id not in data.get("greeted_chats", []):
            reply = data.get("greeting_text", "Hello! Thanks for reaching out.")
            greeted = list(data.get("greeted_chats", []))
            greeted.append(chat_id)
            await db.update_business_data(owner_id, {"greeted_chats": greeted[-1000:]})
        if not reply and data.get("autoreply_enabled"):
            reply = data.get("autoreply_text", DEFAULT_REPLY)

        if not reply or not await db.business_mark_reply(owner_id, chat_id):
            return

        await message.reply_text(reply, parse_mode=enums.ParseMode.DISABLED)
        fields = {"reply_count": int(data.get("reply_count", 0)) + 1}
        if matched_rule:
            fields["rule_match_count"] = int(data.get("rule_match_count", 0)) + 1
        await db.update_business_data(owner_id, fields)
    except Exception:
        logger.exception("Telegram Business automation failed for connection %s.", connection_id)
