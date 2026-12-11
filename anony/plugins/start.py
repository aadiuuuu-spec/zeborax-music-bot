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
    upload = None
    rich_welcome = (
        '<blockquote expandable>'
        '<figure><video src="tg://video?id=welcome_video"></video>'
        '<figcaption>♫ ᴢᴇᴠᴏʀᴀX ᴍᴜsɪᴄ • ᴡᴇʟᴄᴏᴍᴇ</figcaption></figure>'
        "<h2>🎶 ʜᴇʏ ʙᴧʙʏ</h2>"
        "<p>ʏᴏᴜʀ ᴠɪʙᴇs ꜱєєм ꜱσ ғɪηє ᴛσᴅᴧʏ<br>"
        f"<b>{display_name}</b></p>"
        "<h3>🎶 ⊚ ᴛʜɪꜱ ɪs ˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪ 🎶</h3>"
        "<p>➻ ᴍᴧɢɪᴄᴧʟ ᴍᴜsɪᴄ • sɪʟᴇɴᴛ ғᴇᴇʟ 🎧<br>"
        "ғᴏʀ ɢᴜɪᴅᴀɴᴄᴇ, ᴛᴀᴘ ᴏη ʜᴇʟᴘ ᴀɴᴅ ᴇɴᴊᴏʏ ᴛʜᴇ ᴠɪʙᴇ ✨</p>"
        "<ul><li>ᴍᴜsɪᴄ ɪɴ ᴠᴏɪᴄᴇ ᴄʜᴀᴛs</li>"
        "<li>ǫᴜɪᴄᴋ sᴇᴀʀᴄʜ • sᴍᴏᴏᴛʜ ᴘʟᴀʏʙᴀᴄᴋ</li>"
        "<li>ǫᴜᴇᴜᴇ • ᴘʟᴀʏᴇʀ ᴄᴏɴᴛʀᴏʟs</li></ul>"
        "<footer>ᴘʀᴇss ᴀ ʙᴜᴛᴛᴏɴ ʙᴇʟᴏᴡ ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ.</footer>"
        "</blockquote>"
    )
    try:
        rich_media, upload = await buttons.prepare_rich_video(
            message.chat.id, video_url, "welcome_video"
        )
        # Delete the temporary upload before publishing the card so users only
        # see the final quoted Rich Message, not a second video message.
        await buttons.delete_temporary_upload(upload)
        upload = None
        if private:
            await buttons.rich_send(
                chat_id=message.chat.id,
                text=rich_welcome,
                reply_markup=key,
                expandable=False,
                native_buttons=True,
                media=[rich_media],
            )
        else:
            await buttons.rich_reply(
                message,
                rich_welcome,
                reply_markup=key,
                expandable=False,
                native_buttons=True,
                media=[rich_media],
            )
    except Exception as exc:
        logger.warning(f"Rich welcome failed for {message.chat.id}: {exc}")
        await buttons.delete_temporary_upload(upload)
        upload = None
        await message.reply_video(
            video=video_url,
            caption=buttons._legacy_text(rich_welcome),
            reply_markup=key,
            quote=not private,
        )
    finally:
        await buttons.delete_temporary_upload(upload)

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
                '<figure><video src="tg://video?id=group_welcome"></video>'
                '<figcaption>♫ ᴢᴇᴠᴏʀᴀX ᴍᴜsɪᴄ • ᴡᴇʟᴄᴏᴍᴇ</figcaption></figure>'
                f"<h2>🎧 THANKS FOR ADDING {bot_name}!</h2>"
                "<p>"
                f"HEY {added_by} 👋<br>"
                f"THANK YOU FOR ADDING {bot_name} TO {group_name}!<br>"
                "STREAM MUSIC IN YOUR VOICE CHAT AND ENJOY THE FEATURES.<br>"
                "TYPE <code>/play</code> TO START PLAYING! 🏠"
                "</p></blockquote>"
            )
            upload = None
            try:
                rich_media, upload = await buttons.prepare_rich_video(
                    message.chat.id,
                    "https://raw.githubusercontent.com/aadiuuuu-spec/"
                    "zeborax-music-bot/main/start.mp4",
                    "group_welcome",
                )
                # Keep the temporary upload invisible as a standalone message.
                await buttons.delete_temporary_upload(upload)
                upload = None
                await buttons.rich_reply(
                    message,
                    welcome_card,
                    reply_markup=buttons.start_key(message.lang, False),
                    expandable=False,
                    native_buttons=True,
                    media=[rich_media],
                )
            except Exception as exc:
                logger.warning(
                    f"Group welcome Rich Message failed in {message.chat.id}: {exc}"
                )
                await message.reply_video(
                    video="https://raw.githubusercontent.com/aadiuuuu-spec/"
                    "zeborax-music-bot/main/start.mp4",
                    caption=buttons._legacy_text(welcome_card),
                    reply_markup=buttons.start_key(message.lang, False),
                    quote=True,
                )
            finally:
                await buttons.delete_temporary_upload(upload)
