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


@app.on_callback_query(filters.regex(r"^controls (pause|resume|skip|shuffle|force|replay|stop|status) ") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _controls(_, query: types.CallbackQuery):
    args = query.data.split()
    if len(args) < 3:
        return await query.answer("Invalid player action.", show_alert=True)

    action, chat_id = args[1], int(args[2])
    qaction = len(args) == 4 and args[3] == "q"
    user = user_mention(query.from_user)

    if query.message.chat.id != chat_id:
        return await query.answer("This player control belongs to another chat.", show_alert=True)

    if not await db.get_call(chat_id):
        return await query.answer(query.lang["not_playing"], show_alert=True)

    if action == "status":
        return await query.answer()

    if action == "pause" and not await db.playing(chat_id):
        return await query.answer(query.lang["play_already_paused"], show_alert=True)
    if action == "resume" and await db.playing(chat_id):
        return await query.answer(query.lang["play_not_paused"], show_alert=True)

    media = None
    if action == "force":
        if len(args) != 4:
            return await query.answer("This queue action has expired.", show_alert=True)
        pos, media = queue.check_item(chat_id, args[3])
        if not media or pos == -1:
            await query.answer(query.lang["play_expired"], show_alert=True)
            return await buttons.rich_edit(query.message, query.lang["play_expired"])

    if action not in {"pause", "resume", "skip", "shuffle", "force", "replay", "stop"}:
        return await query.answer("Unknown player action.", show_alert=True)

    # Acknowledge the callback exactly once before running the voice-chat action.
    await query.answer()

    try:
        if action == "pause":
            await anon.pause(chat_id)
            if qaction:
                return await query.edit_message_reply_markup(
                    reply_markup=buttons.queue_markup(chat_id, query.lang["paused"], False)
                )
            status = query.lang["paused"]
            reply = query.lang["play_paused"].format(user)

        elif action == "resume":
            await anon.resume(chat_id)
            if qaction:
                return await query.edit_message_reply_markup(
                    reply_markup=buttons.queue_markup(chat_id, query.lang["playing"], True)
                )
            status = None
            reply = query.lang["play_resumed"].format(user)

        elif action == "skip":
            await anon.play_next(chat_id)
            reply = query.lang["play_skipped"].format(user)

        elif action == "shuffle":
            count = queue.shuffle_upcoming(chat_id)
            reply = (
                f"🔀 Shuffled {count} upcoming tracks. The current track was not changed."
                if count else "There are not enough upcoming tracks to shuffle."
            )

        elif action == "force":
            current = queue.get_current(chat_id)
            if current and current.message_id:
                try:
                    await app.delete_messages(
                        chat_id=chat_id,
                        message_ids=[current.message_id, media.message_id],
                        revoke=True,
                    )
                except Exception:
                    pass
            queue.force_add(chat_id, media, remove=pos)
            media.message_id = None
            msg = await app.send_message(chat_id=chat_id, text=query.lang["play_next"])
            if not media.file_path:
                media.file_path = await yt.download(media.id, video=media.video)
            media.message_id = msg.id
            return await anon.play_media(chat_id, msg, media)

        elif action == "replay":
            current = queue.get_current(chat_id)
            if not current:
                return await app.send_message(chat_id, query.lang["not_playing"])
            current.user = user
            await anon.replay(chat_id)
            reply = query.lang["play_replayed"].format(user)

        elif action == "stop":
            await anon.stop(chat_id)
            reply = query.lang["play_stopped"].format(user)

        if action in {"skip", "replay", "stop"}:
            await query.message.reply_text(reply, quote=False)
            if action == "stop":
                try:
                    await query.message.delete()
                except Exception:
                    pass
        else:
            await anon.update_player_card(
                query.message,
                chat_id,
                status=status if action != "resume" else None,
                action=reply,
                playing=action != "pause",
            )
    except Exception as exc:
        logger.exception(f"Player control '{action}' failed in {chat_id}: {exc}")
        try:
            await query.message.reply_text(
                "⚠️ That player action failed. Please try again."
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


@app.on_callback_query(filters.regex(r"^help") & ~app.bl_users)
@lang.language()
async def _help(_, query: types.CallbackQuery):
    data = query.data.split()
    if len(data) == 1:
        return await query.answer(url=f"https://t.me/{app.username}?start=help")

    category = data[1]
    if category == "back":
        return await buttons.rich_edit(
            query.message, query.lang["help_menu"],
            reply_markup=buttons.help_markup(query.lang),
            native_buttons=True,
        )
    if category == "close":
        try:
            await query.message.delete()
            if query.message.reply_to_message:
                await query.message.reply_to_message.delete()
        except Exception:
            pass
        return

    brand = "<h2>˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼</h2>"
    music_intro = (
        brand
        + "<h3>🎧 ᴍᴜsɪᴄ & ᴘʟᴀʏʙᴀᴄᴋ</h3>"
        + "<p>SEARCH, QUEUE AND CONTROL MUSIC IN YOUR GROUP VOICE CHAT.</p>"
        + "<p><b>Choose a section below:</b></p>"
        + "<blockquote>💡 Tap a section to view its commands and explanations.</blockquote>"
    )
    music_pages = {
        "music_play": (
            brand
            + "<blockquote><h3>👑 VOICE CHAT AUDIO & VIDEO</h3>"
            + "<p>🎧 <b>PLAY MUSIC IN YOUR GROUP VOICE CHAT</b></p>"
            + "<p>Choose a command below to stream audio, video, or search for tracks.</p>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/play [song/link]</code></td><td>STREAMS AUDIO IN THE GROUP VOICE CHAT.</td></tr>"
            + "<tr><td><code>/vplay [video/link]</code></td><td>STREAMS VIDEO IN THE GROUP VOICE CHAT.</td></tr>"
            + "<tr><td><code>/playforce [song]</code></td><td>PLAYS THE AUDIO REQUEST NEXT, AHEAD OF THE QUEUE.</td></tr>"
            + "<tr><td><code>/vplayforce [video]</code></td><td>PLAYS THE VIDEO REQUEST NEXT, AHEAD OF THE QUEUE.</td></tr>"
            + "<tr><td><code>/song [query]</code></td><td>SEARCHES MULTIPLE TRACKS AND OPENS RESULTS TO CHOOSE FROM.</td></tr>"
            + "</tbody></table>"
            + "<p>💡 <b>TIP:</b> ENTER A SONG NAME OR A SUPPORTED MEDIA LINK. "
            + "USE <code>/song</code> WHEN YOU WANT TO BROWSE RESULTS.</p></blockquote>"
        ),
        "music_queue": (
            brand + "<blockquote><h3>♫ QUEUE & SAVED TRACKS</h3>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/queue</code> / <code>/playing</code></td><td>SHOWS THE CURRENT PLAYBACK QUEUE.</td></tr>"
            + "<tr><td><code>/favs</code> / <code>/favorites</code></td><td>OPENS YOUR PERSONAL SAVED-TRACK LIBRARY.</td></tr>"
            + "<tr><td><code>/playfav [track ID]</code></td><td>PLAYS A TRACK FROM YOUR SAVED LIBRARY.</td></tr>"
            + "<tr><td><code>/unfav [track ID]</code></td><td>REMOVES A TRACK FROM YOUR SAVED LIBRARY.</td></tr>"
            + "<tr><td><code>/move [from] [to]</code></td><td>CHANGES THE POSITION OF A TRACK IN THE QUEUE.</td></tr>"
            + "</tbody></table></blockquote>"
        ),
        "music_controls": (
            brand + "<blockquote><h3>⏯ PLAYER CONTROLS</h3>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/pause</code></td><td>PAUSES THE CURRENT TRACK.</td></tr>"
            + "<tr><td><code>/resume</code></td><td>RESUMES PLAYBACK.</td></tr>"
            + "<tr><td><code>/skip</code> / <code>/next</code></td><td>PLAYS THE NEXT TRACK IN THE QUEUE.</td></tr>"
            + "<tr><td><code>/stop</code> / <code>/end</code></td><td>STOPS VOICE-CHAT PLAYBACK.</td></tr>"
            + "<tr><td><code>/seek [seconds]</code></td><td>SEEKS FORWARD IN THE CURRENT TRACK.</td></tr>"
            + "<tr><td><code>/seekback [seconds]</code></td><td>SEEKS BACKWARD IN THE CURRENT TRACK.</td></tr>"
            + "<tr><td><code>/loop [1-10|off]</code></td><td>REPEATS THE CURRENT TRACK OR TURNS LOOPING OFF.</td></tr>"
            + "<tr><td><code>/autoplay [on|off]</code></td><td>ENABLES OR DISABLES RELATED-SONG AUTOPLAY.</td></tr>"
            + "<tr><td><code>/voteskip</code></td><td>STARTS A LISTENER VOTE TO SKIP THE CURRENT TRACK.</td></tr>"
            + "<tr><td><code>/shuffle</code></td><td>SHUFFLES UPCOMING TRACKS.</td></tr>"
            + "<tr><td><code>/clearqueue</code> / <code>/clearq</code></td><td>CLEARS ALL UPCOMING TRACKS.</td></tr>"
            + "</tbody></table>"
            + "<footer>PLAYBACK CONTROLS ARE ALSO AVAILABLE ON THE PLAYER CARD.</footer></blockquote>"
        ),
    }
    if category == "music":
        return await buttons.rich_edit(
            query.message, music_intro,
            reply_markup=buttons.help_music_markup(),
            native_buttons=True,
        )
    if category in music_pages:
        return await buttons.rich_edit(
            query.message, music_pages[category],
            reply_markup=buttons.help_music_page_markup(),
            native_buttons=True,
        )

    pages = {
        "group": (
            brand + "<h3>🛡 GROUP SETTINGS</h3>"
            + "<p>TOOLS FOR GROUP ADMINS TO MANAGE PLAYBACK AND BOT SETTINGS.</p>"
            + "<details open><summary>⚙️ PLAYBACK ACCESS</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/settings</code> / <code>/playmode</code></td><td>OPENS GROUP PLAYBACK SETTINGS.</td></tr>"
            + "<tr><td><code>/auth [user]</code></td><td>ALLOWS A USER TO CONTROL PLAYBACK.</td></tr>"
            + "<tr><td><code>/unauth [user]</code></td><td>REMOVES A USER'S PLAYBACK ACCESS.</td></tr>"
            + "<tr><td><code>/authlist</code></td><td>SHOWS USERS AUTHORIZED TO CONTROL PLAYBACK.</td></tr>"
            + "<tr><td><code>/admincache</code> / <code>/reload</code></td><td>REFRESHES THE GROUP ADMIN CACHE.</td></tr>"
            + "</tbody></table></details>"
            + "<details><summary>🔔 VOICE CHAT & JOIN REQUESTS</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/vclogger [on|off]</code> / <code>/vclog</code></td><td>ENABLES OR DISABLES VOICE-CHAT EVENT LOGGING.</td></tr>"
            + "<tr><td><code>/joinreq [on|off]</code></td><td>ENABLES OR DISABLES JOIN-REQUEST PRIVATE MESSAGES.</td></tr>"
            + "</tbody></table></details>"
            + "<footer>GROUP SETTINGS REQUIRE THE RELEVANT ADMIN PERMISSIONS.</footer>"
        ),
        "tools": (
            brand + "<h3>⚙️ BOT TOOLS</h3><p>QUICK ACCESS TO THE BOT'S MAIN TOOLS.</p>"
            + "<details open><summary>🚀 GETTING STARTED</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/start</code></td><td>OPENS THE WELCOME PANEL.</td></tr>"
            + "<tr><td><code>/help</code></td><td>OPENS THIS COMMAND CENTER.</td></tr>"
            + "</tbody></table></details>"
            + "<details><summary>🌐 LANGUAGE</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/lang</code> / <code>/language</code></td><td>OPENS THE LANGUAGE SELECTOR.</td></tr>"
            + "</tbody></table></details>"
            + "<details><summary>📊 STATUS & STATS</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/ping</code> / <code>/alive</code></td><td>CHECKS BOT RESPONSE AND UPTIME.</td></tr>"
            + "<tr><td><code>/stats</code></td><td>SHOWS BOT STATISTICS.</td></tr>"
            + "</tbody></table></details>"
        ),
        "sudo": (
            brand + "<h3>👑 OWNER / SUDO</h3><p>RESTRICTED MAINTENANCE AND MANAGEMENT COMMANDS.</p>"
            + "<details open><summary>👑 SUDO MANAGEMENT</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/addsudo [user]</code></td><td>ADDS A SUDO USER (OWNER ONLY).</td></tr>"
            + "<tr><td><code>/delsudo [user]</code> / <code>/rmsudo [user]</code></td><td>REMOVES A SUDO USER (OWNER ONLY).</td></tr>"
            + "<tr><td><code>/listsudo</code> / <code>/sudolist</code></td><td>LISTS SUDO USERS.</td></tr>"
            + "</tbody></table></details>"
            + "<details><summary>📡 BROADCAST & SERVICE</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/broadcast [reply]</code></td><td>BROADCASTS A REPLIED-TO MESSAGE.</td></tr>"
            + "<tr><td><code>/logs</code></td><td>SENDS THE BOT LOG FILE.</td></tr>"
            + "<tr><td><code>/logger [on|off]</code></td><td>ENABLES OR DISABLES PLAY LOGGING.</td></tr>"
            + "<tr><td><code>/restart</code></td><td>RESTARTS THE BOT.</td></tr>"
            + "</tbody></table></details>"
            + "<details><summary>🚫 BLACKLIST</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/blacklist [chat ID|@username]</code></td><td>BLOCKS A CHAT OR USER.</td></tr>"
            + "<tr><td><code>/unblacklist [chat ID|@username]</code> / <code>/whitelist</code></td><td>REMOVES A CHAT OR USER FROM THE BLACKLIST.</td></tr>"
            + "</tbody></table></details>"
            + "<details><summary>🛠 OWNER-ONLY TOOLS</summary>"
            + "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "<tr><td><code>/ac</code></td><td>SHOWS THE ACTIVE VOICE-CHAT COUNT.</td></tr>"
            + "<tr><td><code>/activevc</code></td><td>LISTS ACTIVE VOICE CHATS.</td></tr>"
            + "<tr><td><code>/eval [code]</code> / <code>/exec [code]</code></td><td>EXECUTES OWNER-ONLY CODE.</td></tr>"
            + "<tr><td><code>/banall</code></td><td>RUNS THE OWNER-ONLY GROUP MEMBER CLEANUP.</td></tr>"
            + "<tr><td><code>/sbanall</code></td><td>STOPS A RUNNING /banall OPERATION.</td></tr>"
            + "<tr><td><code>/t [user]</code></td><td>ADDS A USER TO THE TARGETED-MESSAGE LIST.</td></tr>"
            + "<tr><td><code>/r [user]</code></td><td>RELEASES A TARGETED USER.</td></tr>"
            + "<tr><td><code>/targets</code></td><td>SHOWS THE TARGETED USERS.</td></tr>"
            + "</tbody></table></details>"
            + "<footer>RESTRICTED COMMANDS ARE AVAILABLE ONLY TO THE OWNER OR SUDO USERS, AS NOTED.</footer>"
        ),
    }
    if category not in pages:
        return await query.answer("Unknown help category.", show_alert=True)
    await buttons.rich_edit(
        query.message, pages[category],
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
