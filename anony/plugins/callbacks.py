# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import errors, filters, types

from anony import anon, app, db, lang, logger, queue, tg, yt
from anony.helpers import admin_check, buttons, can_manage_vc, user_mention


@app.on_callback_query(filters.regex(r"^player_progress$") & ~app.bl_users)
async def _player_progress_noop(_, query: types.CallbackQuery):
    # The progress pill is display-only; acknowledge taps without side effects.
    await query.answer()

@app.on_callback_query(filters.regex(r"^player close$") & ~app.bl_users)
async def _player_close(_, query: types.CallbackQuery):
    # Close only the player card; audio playback continues in the voice chat.
    await query.answer("Player card closed.")
    try:
        await query.message.delete()
    except Exception as exc:
        logger.warning(f"Could not close player card: {exc}")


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
            status = "QUEUE SHUFFLED" if count else "QUEUE UNCHANGED"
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

    def command_table(rows):
        return (
            "<table><thead><tr><th>COMMAND</th><th>EXPLANATION</th></tr></thead><tbody>"
            + "".join(
                f"<tr><td><code>{command}</code></td><td>{description}</td></tr>"
                for command, description in rows
            )
            + "</tbody></table>"
        )

    def section(title, rows):
        return (
            f"<details open><summary>{title}</summary>"
            "<blockquote>" + command_table(rows) + "</blockquote></details>"
        )

    playlist_page = (
        brand + "<blockquote><h3>🎼 PERSONAL PLAYLISTS</h3>"
        + "<p>CREATE YOUR OWN NAMED COLLECTIONS. THESE ARE SEPARATE FROM <code>/favs</code>, SO YOUR EXISTING SAVED TRACKS STAY UNCHANGED.</p>"
        + command_table([
            ("/pcreate NAME", "CREATES A PRIVATE PLAYLIST FOR YOUR ACCOUNT."),
            ("/padd NAME [song or YouTube URL]", "SAVES A SEARCHED TRACK TO THAT PLAYLIST."),
            ("/padd NAME", "SAVES THE CURRENTLY PLAYING YOUTUBE TRACK."),
            ("/pview", "LISTS YOUR PLAYLISTS AND TRACK COUNTS."),
            ("/pview NAME", "SHOWS TRACKS IN A SELECTED PLAYLIST."),
            ("/pplay NAME", "ADDS THE PLAYLIST TRACKS TO THE ACTIVE GROUP QUEUE."),
            ("/premove NAME NUMBER", "REMOVES A TRACK USING ITS NUMBER FROM /pview."),
            ("/pdelete NAME", "DELETES THE SELECTED PLAYLIST."),
            ("/favs", "OPENS YOUR EXISTING FAVOURITES LIBRARY — NOT A CUSTOM PLAYLIST."),
            ("/playfav [track ID]", "PLAYS A TRACK FROM YOUR EXISTING FAVOURITES."),
            ("/unfav [track ID]", "REMOVES A TRACK FROM YOUR EXISTING FAVOURITES."),
        ])
        + "<p>💡 <b>QUICK TIP</b><br>Use short names without spaces, for example <code>/pcreate roadtrip</code>, then <code>/padd roadtrip Arijit Singh</code>.</p>"
        + "</blockquote>"
    )

    music_pages = {
        "music_play": (
            brand + "<blockquote><h3>🎵 PLAY • AUDIO & VIDEO</h3>"
            + "<p>STREAM MUSIC OR VIDEO DIRECTLY IN YOUR GROUP VOICE CHAT.</p>"
            + command_table([
                ("/play [song/link]", "STREAMS AUDIO; SUPPORTED EXTERNAL MUSIC LINKS ARE RESOLVED THROUGH METADATA."),
                ("/cplay [song/link]", "PLAYS AUDIO IN A CHANNEL LIVE STREAM; BOT NEEDS MANAGE VIDEO CHATS PERMISSION."),
                ("/cvplay [video/link]", "PLAYS VIDEO IN A CHANNEL LIVE STREAM; BOT NEEDS MANAGE VIDEO CHATS PERMISSION."),
                ("/live [YouTube URL]", "PLAYS AN ACTIVE YOUTUBE LIVE STREAM AS AUDIO."),
                ("/vlive [YouTube URL]", "PLAYS AN ACTIVE YOUTUBE LIVE STREAM AS VIDEO."),
                ("/vplay [video/link]", "STREAMS VIDEO IN THE GROUP VOICE CHAT."),
                ("/playforce [song]", "MOVES AN AUDIO REQUEST TO THE FRONT OF THE QUEUE."),
                ("/vplayforce [video]", "MOVES A VIDEO REQUEST TO THE FRONT OF THE QUEUE."),
                ("/song [query]", "SEARCHES MULTIPLE TRACKS AND LETS YOU CHOOSE A RESULT."),
                ("/lyrics [song name]", "LOOKS UP LYRICS FOR A SONG OR THE CURRENTLY PLAYING TRACK."),
            ])
            + "<p>💡 <b>QUICK TIP</b><br>Use a song title or supported media link. Use <code>/song</code> to browse search results.</p>"
            + "</blockquote>"
        ),
        "music_queue": (
            brand + "<blockquote><h3>📚 QUEUE & SAVED TRACKS</h3>"
            + "<p>KEEP YOUR NEXT TRACKS ORGANIZED AND SAVE YOUR FAVOURITES.</p>"
            + command_table([
                ("/queue", "SHOWS THE CURRENT TRACK AND UPCOMING QUEUE."),
                ("/playing", "OPENS THE CURRENT PLAYBACK QUEUE."),
                ("/favs", "OPENS YOUR PERSONAL SAVED-TRACK LIBRARY."),
                ("/favorites", "ALIAS FOR YOUR SAVED-TRACK LIBRARY."),
                ("/playfav [track ID]", "PLAYS A TRACK FROM YOUR SAVED LIBRARY."),
                ("/unfav [track ID]", "REMOVES A TRACK FROM YOUR SAVED LIBRARY."),
                ("/pcreate NAME", "CREATES A PRIVATE PLAYLIST IN YOUR PERSONAL LIBRARY."),
                ("/padd NAME [song]", "SAVES A YOUTUBE TRACK; WITHOUT A QUERY, SAVES THE CURRENT TRACK."),
                ("/pview [NAME]", "LISTS YOUR PLAYLISTS OR SHOWS ONE PLAYLIST'S TRACKS."),
                ("/pplay NAME", "QUEUES A SAVED PLAYLIST WHILE VOICE-CHAT PLAYBACK IS ACTIVE."),
                ("/premove NAME NUMBER", "REMOVES A TRACK BY ITS POSITION IN THE PLAYLIST."),
                ("/pdelete NAME", "DELETES ONE OF YOUR PLAYLISTS."),
                ("/move [from] [to]", "CHANGES THE POSITION OF AN UPCOMING TRACK."),
                ("/clearqueue", "REMOVES ALL UPCOMING TRACKS; CURRENT TRACK CONTINUES."),
                ("/clearq", "ALIAS FOR <code>/clearqueue</code>."),
                ("/remove POSITION", "REMOVES ONE UPCOMING TRACK BY ITS QUEUE POSITION."),
                ("/skipto POSITION", "JUMPS TO AN UPCOMING TRACK AND STARTS IT."),
            ])
            + "<p>💡 <b>QUICK TIP</b><br>The current track stays in place when you clear or reorder upcoming tracks.</p>"
            + "</blockquote>"
        ),
        "music_controls": (
            brand + "<blockquote><h3>🎛 PLAYER CONTROLS</h3>"
            + "<p>CONTROL PLAYBACK, TRACK POSITION AND QUEUE BEHAVIOUR.</p>"
            + command_table([
                ("/pause", "PAUSES THE CURRENT TRACK."),
                ("/resume", "RESUMES PAUSED PLAYBACK."),
                ("/skip /next", "MOVES TO THE NEXT TRACK."),
                ("/stop /end", "STOPS VOICE-CHAT PLAYBACK."),
                ("/seek [seconds]", "MOVES FORWARD IN THE CURRENT TRACK."),
                ("/seekback [seconds]", "MOVES BACKWARD IN THE CURRENT TRACK."),
                ("/speed [0.75-1.50]", "CHANGES AUDIO SPEED; THE CURRENT TRACK RESTARTS FROM THE BEGINNING."),
                ("/loop [1-10|off]", "REPEATS THE TRACK OR TURNS LOOPING OFF."),
                ("/autoplay [on|off]", "ENABLES OR DISABLES RELATED-TRACK AUTOPLAY."),
                ("/voteskip", "STARTS A LISTENER VOTE TO SKIP THE TRACK."),
                ("/shuffle", "SHUFFLES UPCOMING TRACKS."),
            ])
            + "<p>💡 <b>QUICK TIP</b><br>Playback buttons are also available on the player card. Only group admins and authorized users can control playback.</p>"
            + "</blockquote>"
        ),
    }

    if category == "playlists":
        return await buttons.rich_edit(
            query.message, playlist_page,
            reply_markup=buttons.help_music_page_markup(),
            native_buttons=True,
        )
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

    section_menus = {
        "community": (
            brand + "<blockquote><h3>🧩 COMMUNITY & UTILITIES</h3>"
            + "<p>MEMBER STATUS, GROUP INTERACTIONS, IMAGE TOOLS AND TRANSLATION.</p>"
            + "<p>Choose a section to view its commands.</p></blockquote>"
        ),
        "group": (
            brand + "<blockquote><h3>🛡 GROUP SETTINGS</h3>"
            + "<p>GROUP ADMIN TOOLS, PLAYBACK PERMISSIONS AND VOICE-CHAT OPTIONS.</p>"
            + "<p>Choose a section to view its commands.</p></blockquote>"
        ),
        "tools": (
            brand + "<blockquote><h3>🧰 BOT TOOLS</h3>"
            + "<p>QUICK ACCESS TO EVERYDAY BOT FEATURES.</p>"
            + "<p>Choose a section to view its commands.</p></blockquote>"
        ),
        "sudo": (
            brand + "<blockquote><h3>👑 OWNER / SUDO</h3>"
            + "<p>RESTRICTED BOT MANAGEMENT AND MAINTENANCE TOOLS.</p>"
            + "<p>Choose a section to view its commands.</p></blockquote>"
        ),
    }

    subsection_pages = {
        "community_members": (
            "community", "💬 MEMBER FEATURES",
            "GROUP MEMBER STATUS, KARMA AND CONTROLLED MENTIONS.",
            [
                ("/afk [reason]", "SETS YOUR AWAY STATUS; MENTION OR REPLY TO AN AFK USER TO SEE THEIR STATUS."),
                ("/brb [reason]", "ALIAS FOR /afk."),
                ("/karma on|off", "ENABLES OR DISABLES GROUP KARMA — ADMINS ONLY."),
                ("/karmastat", "SHOWS THE TOP KARMA SCORES; REPLY TO A MEMBER TO VIEW THEIR SCORE."),
                ("/tagall confirm", "MENTIONS UP TO 50 MEMBERS IN RATE-LIMITED BATCHES — ADMINS ONLY."),
                ("/tagall confirm", "MENTIONS UP TO 500 MEMBERS IN RATE-LIMITED BATCHES — ADMINS ONLY."),
                ("/tagstop", "CANCELS A RUNNING TAGGING TASK."),
                ("/vctag", "MENTIONS UP TO 25 CURRENT VOICE-CHAT PARTICIPANTS — ADMINS ONLY."),
                ("/welcome on|off", "ENABLES OR DISABLES NEW-MEMBER WELCOME MESSAGES — ADMINS ONLY."),
                ("/welcome on|off|status", "CONTROLS THE GROUP WELCOME CARD — ADMINS ONLY."),
                ("/save NAME [text]", "SAVES A GROUP NOTE; REPLY TO A MESSAGE WITH /save NAME TO SAVE ITS TEXT."),
                ("/get NAME", "DISPLAYS A SAVED GROUP NOTE."),
                ("/notes", "LISTS SAVED GROUP NOTES."),
                ("/clear NAME", "DELETES A SAVED GROUP NOTE — ADMINS ONLY."),
                ("/clear NAME", "DELETES A SAVED GROUP NOTE — ADMINS ONLY."),
                ("/filter keyword reply", "ADDS A KEYWORD AUTO-REPLY — ADMINS ONLY."),
                ("/unfilter keyword", "REMOVES A KEYWORD FILTER — ADMINS ONLY."),
                ("/filters", "LISTS GROUP KEYWORD FILTERS."),
                ("/sreply name text", "SAVES A REUSABLE GROUP REPLY — ADMINS ONLY."),
                ("/getreply name", "SENDS A SAVED GROUP REPLY."),
                ("/replies", "LISTS SAVED REPLY NAMES."),
                ("/delreply name", "DELETES A SAVED REPLY — ADMINS ONLY."),
                ("/delreply name", "DELETES A SAVED REPLY — ADMINS ONLY."),
                ("/groupinfo", "SHOWS GROUP ID, MEMBER COUNT AND DESCRIPTION."),
                ("/admins", "LISTS GROUP ADMINS."),
                ("/id", "SHOWS CHAT AND USER IDS."),
                ("/nightmode on 22:00 07:00", "SCHEDULES GROUP READ-ONLY HOURS IN INDIA TIME — ADMINS ONLY."),
                ("/nightmode off|status", "DISABLES OR CHECKS THE NIGHT-MODE SCHEDULE."),
            ],
        ),
        "community_media": (
            "community", "🎨 IMAGE & TEXT TOOLS",
            "CREATE MEMES, HANDWRITING IMAGES, TRANSLATIONS AND HIGH-RESOLUTION RESIZES.",
            [
                ("/mmf TOP; BOTTOM", "REPLY TO A STATIC IMAGE TO ADD TOP AND BOTTOM MEME TEXT."),
                ("/write TEXT", "CONVERTS TEXT OR A REPLIED TEXT MESSAGE INTO A HANDWRITING IMAGE."),
                ("/tr [language]", "TRANSLATES A REPLIED TEXT OR CAPTION; DEFAULT TARGET IS ENGLISH."),
                ("/tr source//target", "TRANSLATES USING EXPLICIT SOURCE AND TARGET LANGUAGE CODES."),
                ("/upscale", "REPLY TO A PHOTO FOR A LOCAL 2× LANCZOS RESIZE WITH LIGHT SHARPENING; NOT AI RESTORATION."),
                ("/upscale", "REPLY TO A PHOTO FOR A LOCAL 2× LANCZOS RESIZE WITH LIGHT SHARPENING; NOT AI RESTORATION."),
                ("/qr text", "GENERATES A QR CODE FROM TEXT OR A URL."),
                ("/weather city", "SHOWS CURRENT WEATHER USING OPEN-METEO."),
                ("/tts lang text", "CONVERTS SHORT TEXT TO SPEECH."),
                ("/font style text", "FORMATS TEXT AS BOLD, ITALIC OR MONOSPACE UNICODE."),
                ("/rps rock|paper|scissors", "PLAYS ROCK, PAPER, SCISSORS."),
                ("/quiz", "STARTS A QUICK MULTIPLE-CHOICE TRIVIA ROUND."),
                ("/answer A|B|C", "SUBMITS YOUR QUIZ ANSWER."),
            ],
        ),
        "community_access": (
            "community", "🔗 GROUP UTILITIES",
            "CREATE INVITE LINKS WITH THE REQUIRED TELEGRAM ADMIN PERMISSIONS.",
            [
                ("/givelink", "CREATES AN INVITE LINK FOR THIS GROUP — GROUP ADMIN ONLY."),
                ("/getlink CHAT_ID", "SENDS CHAT DETAILS AND AN INVITE LINK — SUDO ONLY."),
                ("/getlink CHAT_ID", "SENDS CHAT DETAILS AND AN INVITE LINK — SUDO ONLY."),
                ("/purge", "DELETES UP TO 100 MESSAGES STARTING FROM THE REPLIED MESSAGE — ADMINS ONLY."),
                ("/ban [user]", "BANS A MEMBER — ADMINS ONLY."),
                ("/unban [user]", "REMOVES A MEMBER BAN — ADMINS ONLY."),
                ("/promote [user]", "PROMOTES A MEMBER WITH MODERATION PERMISSIONS — ADMINS ONLY."),
                ("/demote [user]", "REMOVES A MEMBER’S ADMIN PERMISSIONS — ADMINS ONLY."),
                ("/invitelink CHAT_ID", "ALIAS FOR /getlink."),
            ],
        ),
        "group_playback": (
            "group", "⚙️ PLAYBACK ACCESS",
            "CONTROL WHO CAN MANAGE MUSIC AND GROUP PLAYBACK.",
            [
                ("/settings", "OPENS GROUP PLAYBACK SETTINGS."),
                ("/playmode", "OPENS THE GROUP PLAYBACK MODE SETTING."),
                ("/auth [user]", "ALLOWS A USER TO CONTROL PLAYBACK."),
                ("/unauth [user]", "REMOVES A USER'S PLAYBACK ACCESS."),
                ("/authlist", "SHOWS USERS AUTHORIZED TO CONTROL PLAYBACK."),
                ("/admincache /reload", "REFRESHES THE GROUP ADMIN CACHE."),
            ],
        ),
        "group_voice": (
            "group", "🔔 VOICE CHAT & JOIN REQUESTS",
            "MANAGE VOICE-CHAT LOGGING AND JOIN-REQUEST NOTIFICATIONS.",
            [
                ("/vclogger [on|off]", "ENABLES OR DISABLES VOICE-CHAT EVENT LOGGING."),
                ("/vclog", "OPENS THE VOICE-CHAT LOGGER SETTING."),
                ("/joinreq [on|off]", "ENABLES OR DISABLES PRIVATE JOIN-REQUEST MESSAGES."),
            ],
        ),
        "tools_start": (
            "tools", "🚀 GETTING STARTED",
            "OPEN THE BOT'S MAIN HELP AND WELCOME PANELS.",
            [
                ("/start", "OPENS THE WELCOME PANEL."),
                ("/help", "OPENS THIS COMMAND CENTER."),
            ],
        ),
        "tools_language": (
            "tools", "🌐 LANGUAGE",
            "CHOOSE THE LANGUAGE USED BY THE BOT.",
            [
                ("/lang", "OPENS THE LANGUAGE SELECTOR."),
                ("/language", "ALIAS FOR /lang."),
            ],
        ),
        "tools_status": (
            "tools", "📊 STATUS & STATS",
            "CHECK BOT AVAILABILITY AND BASIC STATISTICS.",
            [
                ("/ping", "CHECKS BOT RESPONSE TIME."),
                ("/alive", "CHECKS WHETHER THE BOT IS ONLINE."),
                ("/stats", "SHOWS BOT STATISTICS."),
            ],
        ),
        "sudo_management": (
            "sudo", "👑 SUDO MANAGEMENT",
            "MANAGE USERS WITH ELEVATED BOT PERMISSIONS.",
            [
                ("/addsudo [user]", "ADDS A SUDO USER — OWNER ONLY."),
                ("/delsudo [user]", "REMOVES A SUDO USER — OWNER ONLY."),
                ("/rmsudo [user]", "ALIAS FOR /delsudo."),
                ("/listsudo", "LISTS SUDO USERS."),
                ("/sudolist", "ALIAS FOR /listsudo."),
            ],
        ),
        "sudo_service": (
            "sudo", "📡 BROADCAST & SERVICE",
            "BOT-WIDE ANNOUNCEMENTS AND SERVICE MAINTENANCE.",
            [
                ("/broadcast [reply]", "BROADCASTS A REPLIED-TO MESSAGE."),
                ("/logs", "SENDS THE BOT LOG FILE."),
                ("/logger [on|off]", "ENABLES OR DISABLES PLAY LOGGING."),
                ("/restart", "RESTARTS THE BOT."),
            ],
        ),
        "sudo_blacklist": (
            "sudo", "🚫 BLACKLIST",
            "MANAGE CHATS THAT ARE BLOCKED FROM USING THE BOT.",
            [
                ("/blacklist [chat ID|@username]", "BLOCKS A CHAT OR USER."),
                ("/unblacklist [chat ID|@username]", "REMOVES A CHAT OR USER FROM THE BLACKLIST."),
                ("/whitelist", "ALIAS FOR /unblacklist."),
            ],
        ),
        "sudo_owner": (
            "sudo", "🛠 OWNER-ONLY TOOLS",
            "PRIVATE MAINTENANCE COMMANDS AVAILABLE ONLY TO THE BOT OWNER.",
            [
                ("/ac", "SHOWS THE ACTIVE VOICE-CHAT COUNT."),
                ("/activevc", "LISTS ACTIVE VOICE CHATS."),
                ("/eval [code]", "EXECUTES OWNER-ONLY CODE."),
                ("/exec [code]", "ALIAS FOR /eval."),
            ],
        ),
    }

    if category in section_menus:
        return await buttons.rich_edit(
            query.message, section_menus[category],
            reply_markup=buttons.help_sections_markup(category),
            native_buttons=True,
        )

    if category in subsection_pages:
        parent, title, description, rows = subsection_pages[category]
        page = (
            brand + "<blockquote><h3>" + title + "</h3><p>" + description + "</p>"
            + command_table(rows)
            + "<p>💡 <b>QUICK TIP</b><br>Use the commands with the required arguments and permissions.</p></blockquote>"
        )
        return await buttons.rich_edit(
            query.message, page,
            reply_markup=buttons.help_subsection_markup(parent),
            native_buttons=True,
        )

    return await query.answer("Unknown help category.", show_alert=True)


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
