# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import errors, filters, types

from anony import anon, app, db, lang, logger, queue, tg, yt
from anony.helpers import admin_check, buttons, can_manage_vc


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
    user = query.from_user.mention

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

    elif action == "toggle":
        was_playing = await db.playing(chat_id)
        if was_playing:
            await anon.pause(chat_id)
            status = query.lang["paused"]
            reply = query.lang["play_paused"].format(user)
        else:
            await anon.resume(chat_id)
            status = None
            reply = query.lang["play_resumed"].format(user)

    elif action == "skip":
        await anon.play_next(chat_id)
        status = query.lang["skipped"]
        reply = query.lang["play_skipped"].format(user)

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
                status=status if action not in ["resume", "toggle"] else (status if action == "toggle" else None),
                action=reply,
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
            )
        except Exception as exc:
            logger.warning(
                f"Could not refresh Rich player card after autoplay toggle "
                f"in {chat_id}: {exc}"
            )
        return
    text = (
        "<blockquote>⚡ <b>ᴀᴜᴛᴏᴘʟᴀʏ sᴇᴛᴛɪɴɢs</b>\n\n"
        f"ᴀᴜᴛᴏᴘʟᴀʏ ɪs ᴄᴜʀʀᴇɴᴛʟʏ <b>{status}</b>."
        "</blockquote>"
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
            "<h2>🎧 ᴍᴜsɪᴄ & ᴘʟᴀʏʙᴀᴄᴋ</h2>"
            "<p>sᴇᴀʀᴄʜ, ǫᴜᴇᴜᴇ ᴀɴᴅ ᴄᴏɴᴛʀᴏʟ ᴍᴜsɪᴄ ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ.</p>"
            "<details open><summary>PLAYBACK COMMANDS</summary>"
            "<ul>"
            "<li><code>/play [song name or link]</code> — play audio.</li>"
            "<li><code>/song [query]</code> — search multiple tracks, open a result, then use /play with its link.</li>"
            "<li><code>/favs</code> — open your personal saved-track library.</li>"
            "<li><code>/playfav [track ID]</code> — play a saved track through normal group permissions.</li>"
            "<li><code>/unfav [track ID]</code> — remove a saved track.</li>"
            "<li><code>/vplay [song name or link]</code> — play video.</li>"
            "<li><code>/playforce</code> and <code>/vplayforce</code> — move a requested track to the front.</li>"
            "<li><code>/queue</code> or <code>/playing</code> — show the current queue.</li>"
            "<li><code>/pause</code> and <code>/resume</code> — pause or resume playback.</li>"
            "<li><code>/skip</code> or <code>/next</code> — play the next track.</li>"
            "<li><code>/stop</code> or <code>/end</code> — stop playback.</li>"
            "<li><code>/seek [seconds]</code> and <code>/seekback [seconds]</code> — move through the track.</li>"
            "<li><code>/loop [1-10|off]</code> — repeat the current track.</li>"
            "<li><code>/autoplay [on|off]</code> — toggle related-song autoplay.</li>"
            "<li><code>/voteskip</code> — start a listener vote to skip.</li>"
            "<li><code>/shuffle</code> — shuffle upcoming tracks.</li>"
            "<li><code>/clearqueue</code> or <code>/clearq</code> — clear upcoming tracks.</li>"
            "</ul></details>"
            "<footer>Playback controls are available on the player card.</footer>"
        ),
        "group": (
            "<h2>🛡 ɢʀᴏᴜᴘ ᴀᴅᴍɪɴ & sᴇᴛᴛɪɴɢs</h2>"
            "<p>ᴛᴏᴏʟs ғᴏʀ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴛᴏ ᴍᴀɴᴀɢᴇ ᴘʟᴀʏʙᴀᴄᴋ ᴀɴᴅ ʙᴏᴛ sᴇᴛᴛɪɴɢs.</p>"
            "<details open><summary>ADMIN COMMANDS</summary>"
            "<ul>"
            "<li><code>/settings</code> or <code>/playmode</code> — playback permissions, command deletion and language.</li>"
            "<li><code>/joinreq on|off</code> — send a private DM when someone requests to join.</li>"
            "<li><code>/vclogger on|off</code> or <code>/vclog</code> — manage voice-chat event logging.</li>"
            "<li><code>/auth [user]</code> — allow a user to control playback.</li>"
            "<li><code>/unauth [user]</code> — remove playback access.</li>"
            "<li><code>/authlist</code> — show authorized users.</li>"
            "<li><code>/admincache</code> or <code>/reload</code> — refresh the group admin cache.</li>"
            "</ul></details>"
            "<footer>Group settings require the relevant admin permissions.</footer>"
        ),
        "tools": (
            "<h2>⚙️ ʙᴏᴛ ᴛᴏᴏʟs</h2>"
            "<p>ǫᴜɪᴄᴋ ᴀᴄᴄᴇss ᴛᴏ ᴛʜᴇ ʙᴏᴛ's ᴍᴀɪɴ ᴛᴏᴏʟs.</p>"
            "<ul>"
            "<li><code>/start</code> — open the welcome panel.</li>"
            "<li><code>/help</code> — open this Command Center.</li>"
            "<li><code>/lang</code> or <code>/language</code> — choose the bot language.</li>"
            "<li><code>/ping</code> or <code>/alive</code> — check bot response and uptime.</li>"
            "<li><code>/stats</code> — view bot statistics.</li>"
            "</ul>"
        ),
        "sudo": (
            "<h2>👑 ᴏᴡɴᴇʀ & sᴜᴅᴏ ᴛᴏᴏʟs</h2>"
            "<p>ʀᴇsᴛʀɪᴄᴛᴇᴅ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴀɴᴅ ᴍᴀɴᴀɢᴇᴍᴇɴᴛ ᴄᴏᴍᴍᴀɴᴅs.</p>"
            "<details open><summary>PRIVILEGED COMMANDS</summary>"
            "<ul>"
            "<li><code>/addsudo [user]</code> — add a sudo user.</li>"
            "<li><code>/delsudo</code> or <code>/rmsudo [user]</code> — remove a sudo user.</li>"
            "<li><code>/listsudo</code> or <code>/sudolist</code> — list sudo users.</li>"
            "<li><code>/broadcast</code> — send a broadcast message.</li>"
            "<li><code>/restart</code>, <code>/logs</code> and <code>/logger</code> — maintenance tools.</li>"
            "<li><code>/blacklist</code>, <code>/unblacklist</code> and <code>/whitelist</code> — manage blocked users/chats.</li>"
            "<li><code>/ac</code> or <code>/activevc</code> — inspect active voice chats.</li>"
            "<li><code>/eval</code> or <code>/exec</code> — owner-only code execution.</li>"
            "<li><code>/banall</code> — owner-only group member cleanup; <code>/sbanall</code> stops it.</li>"
            "<li><code>/t [user]</code> — add a user to the targeted-message list.</li>"
            "<li><code>/r [user]</code> — release a targeted user.</li>"
            "<li><code>/targets</code> — show targeted users.</li>"
            "</ul></details>"
            "<footer>These commands are restricted to the bot owner or sudo users.</footer>"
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
