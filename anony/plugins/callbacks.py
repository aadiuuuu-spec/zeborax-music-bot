# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import errors, filters, types

from anony import anon, app, db, lang, logger, queue, tg, yt
from anony.helpers import admin_check, buttons, can_manage_vc, user_mention


@app.on_callback_query(filters.regex(r"^favorites save ") & ~app.bl_users)
@lang.language()
async def _favorites_callback(_, query: types.CallbackQuery):
    chat_id = int(query.data.split()[2])
    media = queue.get_current(chat_id)
    if not media:
        return await query.answer(query.lang["not_playing"], show_alert=True)

    from anony.helpers import Track
    if not isinstance(media, Track):
        return await query.answer(
            "Favorites currently supports YouTube tracks only.",
            show_alert=True,
        )

    saved = await db.add_favorite(query.from_user.id, media)
    return await query.answer(
        "♡ Added to your personal favorites."
        if saved else "This track is already in your favorites.",
        show_alert=True,
    )

@app.on_callback_query(filters.regex("cancel_dl") & ~app.bl_users)
@lang.language()
async def cancel_dl(_, query: types.CallbackQuery):
    await query.answer()
    await tg.cancel(query)


@app.on_callback_query(filters.regex("controls") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _controls(_, query: types.CallbackQuery):
    args = query.data.split()
    action, chat_id = args[1], int(args[2])
    qaction = len(args) == 4
    user = user_mention(query.from_user)

    if not await db.get_call(chat_id):
        try:
            return await query.answer(query.lang["not_playing"], show_alert=True)
        except errors.QueryIdInvalid:
            try:
                await query.message.delete()
            except Exception:
                pass
            return

    if action == "status":
        return await query.answer()

    try:
        await query.answer(query.lang["processing"], show_alert=True)
    except errors.QueryIdInvalid:
        try:
            await query.message.delete()
        except Exception:
            pass
        return

    if action == "pause":
        if not await db.playing(chat_id):
            return await query.answer(
                query.lang["play_already_paused"], show_alert=True
            )
        await anon.pause(chat_id)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(chat_id, query.lang["paused"], False)
            )
        status = query.lang["paused"]
        reply = query.lang["play_paused"].format(user)

    elif action == "resume":
        if await db.playing(chat_id):
            return await query.answer(query.lang["play_not_paused"], show_alert=True)
        await anon.resume(chat_id)
        if qaction:
            return await query.edit_message_reply_markup(
                reply_markup=buttons.queue_markup(chat_id, query.lang["playing"], True)
            )
        reply = query.lang["play_resumed"].format(user)

    elif action == "skip":
        await anon.play_next(chat_id)
        status = query.lang["skipped"]
        reply = query.lang["play_skipped"].format(user)

    elif action == "shuffle":
        count = queue.shuffle_upcoming(chat_id)
        status = "QUEUE SHUFFLED" if count else "QUEUE UNCHANGED"
        reply = (
            f"🔀 Shuffled {count} upcoming tracks. The current track was not changed."
            if count
            else "Not enough upcoming tracks to shuffle."
        )

    elif action == "force":
        pos, media = queue.check_item(chat_id, args[3])
        if not media or pos == -1:
            return await buttons.rich_edit(query.message, query.lang["play_expired"])

        m_id = queue.get_current(chat_id).message_id
        queue.force_add(chat_id, media, remove=pos)
        try:
            await app.delete_messages(
                chat_id=chat_id, message_ids=[m_id, media.message_id], revoke=True
            )
            media.message_id = None
        except Exception:
            pass

        msg = await app.send_message(chat_id=chat_id, text=query.lang["play_next"])
        if not media.file_path:
            media.file_path = await yt.download(media.id, video=media.video)
        media.message_id = msg.id
        return await anon.play_media(chat_id, msg, media)

    elif action == "replay":
        media = queue.get_current(chat_id)
        media.user = user
        await anon.replay(chat_id)
        status = query.lang["replayed"]
        reply = query.lang["play_replayed"].format(user)

    elif action == "stop":
        await anon.stop(chat_id)
        status = query.lang["stopped"]
        reply = query.lang["play_stopped"].format(user)

    try:
        if action in ["skip", "replay", "stop"]:
            await query.message.reply_text(reply, quote=False)
            await query.message.delete()
        else:
            await anon.update_player_card(
                query.message,
                chat_id,
                status=status if action != "resume" else None,
                action=reply,
                playing=action != "pause",
            )
    except Exception:
        pass


@app.on_callback_query(filters.regex(r"^autoplay (enable|disable|toggle) ") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _autoplay_toggle(_, query: types.CallbackQuery):
    action, chat_id = query.data.split()[1:]
    chat_id = int(chat_id)
    enabled = not await db.get_autoplay(chat_id) if action == "toggle" else action == "enable"
    await db.set_autoplay(chat_id, enabled)
    status = "ᴇɴᴀʙʟᴇᴅ" if enabled else "ᴅɪsᴀʙʟᴇᴅ"
    if action == "toggle":
        await query.answer("Autoplay enabled" if enabled else "Autoplay disabled")
        try:
            await anon.update_player_card(
                query.message,
                chat_id,
                status=f"AUTOPLAY {status}",
                playing=await db.playing(chat_id),
            )
        except Exception as exc:
            logger.warning(
                f"Could not refresh Rich player card after autoplay toggle "
                f"in {chat_id}: {exc}"
            )
        return
    text = (
        "<blockquote>⚡ <b>ᴀᴜᴛᴏᴘʟᴀʏ sᴇᴛᴛɪɴɢs</b><br><br>"
        f"ᴀᴜᴛᴏᴘʟᴀʏ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <b>{status}</b>.</blockquote>"
    )
    await query.answer("Autoplay enabled" if enabled else "Autoplay disabled")
    await buttons.rich_edit(
        query.message, text, reply_markup=buttons.autoplay_markup(chat_id)
    )


@app.on_callback_query(filters.regex("help") & ~app.bl_users)
@lang.language()
async def _help(_, query: types.CallbackQuery):
    data = query.data.split()
    if len(data) == 1:
        return await query.answer(url=f"https://t.me/{app.username}?start=help")

    if data[1] == "back":
        return await buttons.rich_edit(
            query.message, query.lang["help_menu"],
            reply_markup=buttons.help_markup(query.lang),
            native_buttons=True,
        )
    elif data[1] == "close":
        try:
            await query.message.delete()
            return await query.message.reply_to_message.delete()
        except Exception:
            return

    pages = {
        "music": (
            "<h2>˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼</h2><h3>🎧 ᴍᴜsɪᴄ & ᴘʟᴀʏʙᴀᴄᴋ</h3><p>sᴇᴀʀᴄʜ, ǫᴜᴇᴜᴇ ᴀɴᴅ ᴄᴏɴᴛʀᴏʟ ᴍᴜsɪᴄ ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ.</p>"
            "<details open><summary>▶ PLAY</summary>"
            "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            "<tr><td><code>/play [song name or link]</code></td><td>Stream audio in the group voice chat.</td></tr>"
            "<tr><td><code>/vplay [song name or link]</code></td><td>Stream video in the group voice chat.</td></tr>"
            "<tr><td><code>/playforce [song name or link]</code></td><td>Move an audio request to the front of the queue.</td></tr>"
            "<tr><td><code>/vplayforce [song name or link]</code></td><td>Move a video request to the front of the queue.</td></tr>"
            "<tr><td><code>/song [query]</code></td><td>Search for tracks and open a result to play.</td></tr>"
            "</tbody></table></details>"
            "<details><summary>♫ QUEUE & SAVED TRACKS</summary>"
            "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            "<tr><td><code>/queue</code> / <code>/playing</code></td><td>Show the current playback queue.</td></tr>"
            "<tr><td><code>/favs</code> / <code>/favorites</code></td><td>Open your personal saved-track library.</td></tr>"
            "<tr><td><code>/playfav [track ID]</code></td><td>Play a saved track using normal group permissions.</td></tr>"
            "<tr><td><code>/unfav [track ID]</code></td><td>Remove a track from your saved library.</td></tr>"
            "<tr><td><code>/move [from] [to]</code></td><td>Reorder upcoming tracks without changing the current track.</td></tr>"
            "</tbody></table></details>"
            "<details><summary>⏯ PLAYER CONTROLS</summary>"
            "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            "<tr><td><code>/pause</code></td><td>Pause the current playback.</td></tr>"
            "<tr><td><code>/resume</code></td><td>Resume paused playback.</td></tr>"
            "<tr><td><code>/skip</code> / <code>/next</code></td><td>Skip to the next track.</td></tr>"
            "<tr><td><code>/stop</code> / <code>/end</code></td><td>Stop voice-chat playback.</td></tr>"
            "<tr><td><code>/seek [seconds]</code></td><td>Move forward in the current track.</td></tr>"
            "<tr><td><code>/seekback [seconds]</code></td><td>Move backward in the current track.</td></tr>"
            "<tr><td><code>/loop [1-10|off]</code></td><td>Repeat the current track the selected number of times, or turn looping off.</td></tr>"
            "<tr><td><code>/autoplay [on|off]</code></td><td>Enable or disable related-song autoplay.</td></tr>"
            "<tr><td><code>/voteskip</code></td><td>Start a listener vote to skip the current track.</td></tr>"
            "<tr><td><code>/shuffle</code></td><td>Shuffle the upcoming tracks.</td></tr>"
            "<tr><td><code>/clearqueue</code> / <code>/clearq</code></td><td>Clear all upcoming tracks.</td></tr>"
            "</tbody></table></details><footer>Playback controls are also available on the player card.</footer>"
        ),
        "group": (
            "<h2>˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼</h2><h3>🛡 ɢʀᴏᴜᴘ sᴇᴛᴛɪɴɢs</h3><p>ᴛᴏᴏʟs ғᴏʀ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴛᴏ ᴍᴀɴᴀɢᴇ ᴘʟᴀʏʙᴀᴄᴋ ᴀɴᴅ ʙᴏᴛ sᴇᴛᴛɪɴɢs.</p>"
            "<details open><summary>⚙️ PLAYBACK ACCESS</summary><blockquote>"
            "<code>/settings</code> — open group playback settings.<br>"
            "<code>/playmode</code> (alias: <code>/settings</code>) — open group playback settings.<br>"
            "<code>/auth [user]</code> — allow a user to control playback.<br>"
            "<code>/unauth [user]</code> — remove playback access.<br>"
            "<code>/authlist</code> — show authorized users.<br>"
            "<code>/admincache</code> — refresh the group admin cache.<br>"
            "<code>/reload</code> (alias: <code>/admincache</code>) — refresh the group admin cache.<br>"
            "</blockquote></details>"
            "<details><summary>🔔 VOICE CHAT & JOIN REQUESTS</summary><blockquote>"
            "<code>/vclogger [on|off]</code> — enable or disable voice-chat event logging.<br>"
            "<code>/vclog</code> (alias: <code>/vclogger</code>) — manage voice-chat event logging.<br>"
            "<code>/joinreq [on|off]</code> — enable or disable join-request private DMs.<br>"
            "</blockquote></details><footer>Group settings require the relevant admin permissions.</footer>"
        ),
        "tools": (
            "<h2>˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼</h2><h3>⚙️ ʙᴏᴛ ᴛᴏᴏʟs</h3><p>ǫᴜɪᴄᴋ ᴀᴄᴄᴇss ᴛᴏ ᴛʜᴇ ʙᴏᴛ's ᴍᴀɪɴ ᴛᴏᴏʟs.</p>"
            "<details open><summary>🚀 GETTING STARTED</summary><blockquote>"
            "<code>/start</code> — open the welcome panel.<br>"
            "<code>/help</code> — open this Command Center.<br>"
            "</blockquote></details>"
            "<details><summary>🌐 LANGUAGE</summary><blockquote>"
            "<code>/lang</code> — choose the bot language.<br>"
            "<code>/language</code> (alias: <code>/lang</code>) — choose the bot language.<br>"
            "</blockquote></details>"
            "<details><summary>📊 STATUS & STATS</summary><blockquote>"
            "<code>/ping</code> — check bot response and uptime.<br>"
            "<code>/alive</code> (alias: <code>/ping</code>) — check bot response and uptime.<br>"
            "<code>/stats</code> — view bot statistics.<br>"
            "</blockquote></details>"
        ),
        "sudo": (
            "<h2>˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼</h2><h3>👑 ᴏᴡɴᴇʀ / sᴜᴅᴏ</h3><p>ʀᴇsᴛʀɪᴄᴛᴇᴅ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴀɴᴅ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ ᴄᴏᴍᴍᴀɴᴅs.</p>"
            "<details open><summary>👑 SUDO MANAGEMENT</summary><blockquote>"
            "<code>/addsudo [user]</code> — add a sudo user (owner only).<br>"
            "<code>/delsudo [user]</code> — remove a sudo user (owner only).<br>"
            "<code>/rmsudo [user]</code> (alias: <code>/delsudo</code>) — remove a sudo user (owner only).<br>"
            "<code>/listsudo</code> — list sudo users.<br>"
            "<code>/sudolist</code> (alias: <code>/listsudo</code>) — list sudo users.<br>"
            "</blockquote></details>"
            "<details><summary>📡 BROADCAST & SERVICE</summary><blockquote>"
            "<code>/broadcast [reply to message]</code> — broadcast a replied-to message.<br>"
            "<code>/logs</code> — send the bot log file.<br>"
            "<code>/logger [on|off]</code> — enable or disable play logging.<br>"
            "<code>/restart</code> — restart the bot.<br>"
            "</blockquote></details>"
            "<details><summary>🚫 BLACKLIST</summary><blockquote>"
            "<code>/blacklist [chat ID|@username]</code> — block a chat or user.<br>"
            "<code>/unblacklist [chat ID|@username]</code> — remove a chat or user from the blacklist.<br>"
            "<code>/whitelist [chat ID|@username]</code> (alias: <code>/unblacklist</code>) — remove a chat or user from the blacklist.<br>"
            "</blockquote></details>"
            "<details><summary>🛠 OWNER-ONLY TOOLS</summary><blockquote>"
            "<code>/ac</code> — show the active voice-chat count (sudo).<br>"
            "<code>/activevc</code> — list active voice chats (sudo).<br>"
            "<code>/eval [code]</code> — execute code (owner only).<br>"
            "<code>/exec [code]</code> (alias: <code>/eval</code>) — execute code (owner only).<br>"
            "<code>/banall</code> — run the owner-only group member cleanup.<br>"
            "<code>/sbanall</code> — stop the running <code>/banall</code> operation.<br>"
            "<code>/t [user]</code> — add a user to the targeted-message list (owner only).<br>"
            "<code>/r [user]</code> — release a targeted user (owner only).<br>"
            "<code>/targets</code> — show targeted users (owner only).<br>"
            "</blockquote></details><footer>Restricted commands are available only to the bot owner or sudo users, as noted.</footer>"
        ),
    }
    category = data[1]
    if category not in pages:
        return await query.answer("Unknown help category.", show_alert=True)
    await buttons.rich_edit(
        query.message,
        pages[category],
        reply_markup=buttons.help_markup(query.lang, True),
        native_buttons=True,
    )


@app.on_callback_query(filters.regex("settings") & ~app.bl_users)
@lang.language()
@admin_check
async def _settings_cb(_, query: types.CallbackQuery):
    cmd = query.data.split()
    if len(cmd) == 1:
        return await query.answer()
    await query.answer(query.lang["processing"], show_alert=True)

    chat_id = query.message.chat.id
    _admin = await db.get_play_mode(chat_id)
    _delete = await db.get_cmd_delete(chat_id)
    _language = await db.get_lang(chat_id)

    if cmd[1] == "delete":
        _delete = not _delete
        await db.set_cmd_delete(chat_id, _delete)
    elif cmd[1] == "play":
        await db.set_play_mode(chat_id, _admin)
        _admin = not _admin
    await query.edit_message_reply_markup(
        reply_markup=buttons.settings_markup(
            query.lang,
            _admin,
            _delete,
            _language,
            chat_id,
        )
    )
