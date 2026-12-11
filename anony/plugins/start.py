# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

import asyncio
import html
from pyrogram import enums, filters, types

from anony import app, config, db, lang, logger
from anony.helpers import buttons, utils


@app.on_message(filters.command(["help"]) & filters.private & ~app.bl_users)
@lang.language()
async def _help(_, m: types.Message):
    await buttons.rich_reply(
        m,
        m.lang["help_menu"],
        reply_markup=buttons.help_markup(m.lang),
        native_buttons=True,
    )


@app.on_message(filters.command(["start"]))
@lang.language()
async def start(_, message: types.Message):
    if message.from_user.id in app.bl_users and message.from_user.id not in db.notified:
        return await buttons.rich_reply(message, message.lang["bl_user_notify"])

    if len(message.command) > 1 and message.command[1] == "help":
        return await _help(_, message)

    private = message.chat.type == enums.ChatType.PRIVATE
    full_name = " ".join(part for part in (message.from_user.first_name, message.from_user.last_name) if part).strip() or "User"
    display_name = html.escape(full_name)
    key = buttons.start_key(message.lang, private)
    video_url = (
        "https://raw.githubusercontent.com/aadiuuuu-spec/"
        "zeborax-music-bot/main/start.mp4"
    )
    rich_media = types.InputRichMessageMedia(
        id="welcome_video",
        media=types.InputMediaVideo(media=video_url),
    )
    rich_welcome = (
        '<blockquote expandable>'
        '<video src="tg://video?id=welcome_video"></video>'
        "<h2>🎶 ʜᴇʏ ʙᴧʙʏ</h2>"
        f"<p>ʏᴏᴜʀ ᴠɪʙᴇs ꜱєєм ꜱσ ғɪηє ᴛσᴅᴧʏ<br><b>{display_name}</b></p>"
        "<hr/>"
        "<h3>🎶 ⊚ ᴛʜɪꜱ ɪꜱ ˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪ 🎶</h3>"
        "<p>➻ ᴍᴧɢɪᴄᴧʟ ᴍᴜsɪᴄ • sɪʟᴇɴᴛ ғᴇᴇʟ 🎧<br>"
        "ғᴏʀ ɢᴜɪᴅᴀɴᴄᴇ, ᴛᴀᴘ ᴏη ʜᴇʟᴘ ᴀɴᴅ ᴇηᴊᴏʏ ᴛʜᴇ ᴠɪʙᴇ ✨</p>"
        "<hr/>"
        "<p>✦ ᴍᴜsɪᴄ ɪɴ ᴠᴏɪᴄᴇ ᴄʜᴀᴛs<br>"
        "✦ ǫᴜɪᴄᴋ sᴇᴀʀᴄʜ • sᴍᴏᴏᴛʜ ᴘʟᴀʏʙᴀᴄᴋ<br>"
        "✦ ǫᴜᴇᴜᴇ • ᴘʟᴀʏᴇʀ ᴄᴏηᴛʀᴏʟs</p>"
        "<hr/>"
        "<p><b>QUICK START</b></p>"
        "<pre>/play song name\n/help</pre>"
        "<p>ᴘʀᴇss ᴀ ʙᴜᴛᴛᴏη ʙᴇʟᴏᴡ ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ.</p>"
        "</blockquote>"
    )
    try:
        if private:
            await buttons.rich_send(
                chat_id=message.chat.id,
                text=rich_welcome,
                reply_markup=key,
                expandable=False,
                native_buttons=True,
                media=[rich_media],
                fallback=False,
            )
        else:
            await buttons.rich_reply(
                message,
                rich_welcome,
                reply_markup=key,
                expandable=False,
                native_buttons=True,
                media=[rich_media],
                fallback=False,
            )
    except Exception as exc:
        logger.warning(f"Rich welcome with video failed for {message.chat.id}: {exc}")
        text_only = rich_welcome.replace(
            '<video src="tg://video?id=welcome_video"></video>', ""
        )
        try:
            if private:
                await buttons.rich_send(
                    chat_id=message.chat.id,
                    text=text_only,
                    reply_markup=key,
                    expandable=False,
                    native_buttons=True,
                    fallback=False,
                )
            else:
                await buttons.rich_reply(
                    message,
                    text_only,
                    reply_markup=key,
                    expandable=False,
                    native_buttons=True,
                    fallback=False,
                )
        except Exception as text_exc:
            logger.error(f"Rich welcome text failed for {message.chat.id}: {text_exc}")
            await message.reply_text(
                buttons._legacy_text(text_only),
                reply_markup=key,
                quote=not private,
            )

    if private:
        if await db.is_user(message.from_user.id):
            return
        await utils.send_log(message)
        await db.add_user(message.from_user.id)
    else:
        if await db.is_chat(message.chat.id):
            return
        await utils.send_log(message, True)
        await db.add_chat(message.chat.id)


@app.on_message(
    filters.regex(r"^/[A-Za-z0-9_]+(?:@[A-Za-z0-9_]+)?(?:\s|$)")
    & filters.group,
    group=-1,
)
async def delete_command_messages(_, message: types.Message):
    """Delete group command messages when command deletion is enabled."""
    if not message.from_user or not await db.get_cmd_delete(message.chat.id):
        return
    try:
        await message.delete()
    except Exception as ex:
        logger.warning(f"Could not delete command in {message.chat.id}: {ex}")


@app.on_message(filters.command(["playmode", "settings"]) & filters.group & ~app.bl_users)
@lang.language()
async def settings(_, message: types.Message):
    admin_only = await db.get_play_mode(message.chat.id)
    cmd_delete = await db.get_cmd_delete(message.chat.id)
    _language = await db.get_lang(message.chat.id)
    await buttons.rich_reply(
        message,
        message.lang["start_settings"].format(message.chat.title),
        reply_markup=buttons.settings_markup(
            message.lang, admin_only, cmd_delete, _language, message.chat.id
        ),
    )


@app.on_message(filters.new_chat_members, group=7)
@lang.language()
async def _new_member(_, message: types.Message):
    if message.chat.type != enums.ChatType.SUPERGROUP:
        return await message.chat.leave()

    await asyncio.sleep(3)
    for member in message.new_chat_members:
        if member.id == app.id:
            if await db.is_chat(message.chat.id):
                return
            await utils.send_log(message, True)
            await db.add_chat(message.chat.id)

            added_by = (
                html.escape(message.from_user.first_name)
                if message.from_user else "A group admin"
            )
            group_name = html.escape(message.chat.title or "your group")
            bot_name = html.escape(config.BOT_NAME)
            welcome_card = (
                '<blockquote expandable>'
                '<video src="tg://video?id=group_welcome"></video>'
                f"<h3>🎧 THANKS FOR ADDING {bot_name}!</h3>"
                f"<p>HEY {added_by} 👋<br>"
                f"THANK YOU FOR ADDING {bot_name} TO {group_name}.</p>"
                "<p>♫ MUSIC IN VOICE CHATS<br>"
                "FAST SEARCH • SMOOTH PLAYBACK • QUEUE</p>"
                "<p>Send <code>/play song name</code> to start.</p>"
                "</blockquote>"
            )
            group_video_url = (
                "https://raw.githubusercontent.com/aadiuuuu-spec/"
                "zeborax-music-bot/main/start.mp4"
            )
            rich_media = types.InputRichMessageMedia(
                id="group_welcome",
                media=types.InputMediaVideo(media=group_video_url),
            )
            try:
                await buttons.rich_reply(
                    message,
                    welcome_card,
                    reply_markup=buttons.start_key(message.lang, False),
                    expandable=False,
                    native_buttons=True,
                    media=[rich_media],
                    fallback=False,
                )
            except Exception as exc:
                logger.warning(
                    f"Group welcome video Rich Message failed in {message.chat.id}: {exc}"
                )
                text_only = welcome_card.replace(
                    '<video src="tg://video?id=group_welcome"></video>', ""
                )
                try:
                    await buttons.rich_reply(
                        message,
                        text_only,
                        reply_markup=buttons.start_key(message.lang, False),
                        expandable=False,
                        native_buttons=True,
                        fallback=False,
                    )
                except Exception as text_exc:
                    logger.error(
                        f"Group welcome text failed in {message.chat.id}: {text_exc}"
                    )
                    await message.reply_text(
                        buttons._legacy_text(text_only),
                        reply_markup=buttons.start_key(message.lang, False),
                        quote=True,
                    )

# Harmless redeploy trigger: welcome flow remains unchanged.
