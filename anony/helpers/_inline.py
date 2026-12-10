# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import enums, types

from anony import app, config, lang
from anony.core.lang import lang_codes


class Inline:
    def __init__(self):
        self.ikm = types.InlineKeyboardMarkup
        self.ikb = types.InlineKeyboardButton

    @staticmethod
    def _rich(text: str, expandable: bool = True) -> types.InputRichMessage:
        """Build a native Telegram Rich Message with a clean quote layout."""
        text = str(text or "")
        if "<blockquote" not in text.lower():
            tag = "blockquote expandable" if expandable else "blockquote"
            text = f"<{tag}>{text}</blockquote>"
        return types.InputRichMessage(html=text)

    async def rich_reply(
        self, message: types.Message, text: str,
        reply_markup: types.InlineKeyboardMarkup = None,
        expandable: bool = True,
    ) -> types.Message | None:
        """Reply with native Rich Messages, quoting the triggering message."""
        return await message.reply_rich(
            rich_message=self._rich(text, expandable),
            reply_markup=reply_markup,
        )

    async def rich_edit(
        self, message: types.Message, text: str,
        reply_markup: types.InlineKeyboardMarkup = None,
        expandable: bool = True,
    ) -> types.Message | None:
        """Edit a message into the same native Rich Message layout."""
        return await message.edit_text(
            rich_message=self._rich(text, expandable),
            reply_markup=reply_markup,
        )

    def cancel_dl(self, text) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text=text, callback_data="cancel_dl")]])

    def controls(
        self,
        chat_id: int,
        status: str = None,
        timer: str = None,
        remove: bool = False,
    ) -> types.InlineKeyboardMarkup:
        keyboard = []
        if status:
            keyboard.append(
                [self.ikb(text=status, callback_data=f"controls status {chat_id}")]
            )
        elif timer:
            keyboard.append(
                [self.ikb(text=timer, callback_data=f"controls status {chat_id}")]
            )

        if not remove:
            keyboard.extend([
                [
                    self.ikb(
                        text="▷",
                        callback_data=f"controls resume {chat_id}",
                        style=enums.ButtonStyle.PRIMARY,
                        icon_custom_emoji_id="5219943216781995020",
                    ),
                    self.ikb(
                        text="II",
                        callback_data=f"controls pause {chat_id}",
                        style=enums.ButtonStyle.SUCCESS,
                        icon_custom_emoji_id="5219672809936006424",
                    ),
                    self.ikb(
                        text="⥁",
                        callback_data=f"controls replay {chat_id}",
                        style=enums.ButtonStyle.PRIMARY,
                        icon_custom_emoji_id="5222108309795908493",
                    ),
                    self.ikb(
                        text="‣‣I",
                        callback_data=f"controls skip {chat_id}",
                        style=enums.ButtonStyle.SUCCESS,
                        icon_custom_emoji_id="5222148368955877900",
                    ),
                    self.ikb(
                        text="▢",
                        callback_data=f"controls stop {chat_id}",
                        style=enums.ButtonStyle.PRIMARY,
                        icon_custom_emoji_id="5357592447557848986",
                    ),
                ],
                [
                    self.ikb(
                        text="➕ Add Me",
                        url=f"https://t.me/{app.username}?startgroup=true",
                        style=enums.ButtonStyle.PRIMARY,
                    ),
                    self.ikb(
                        text="⚡ Autoplay",
                        callback_data=f"autoplay toggle {chat_id}",
                        style=enums.ButtonStyle.SUCCESS,
                    ),
                ],
            ])
        return self.ikm(keyboard)

    def help_markup(
        self, _lang: dict, back: bool = False
    ) -> types.InlineKeyboardMarkup:
        if back:
            rows = [[
                self.ikb(text="‹ Back to Menu", callback_data="help back", style=enums.ButtonStyle.PRIMARY),
                self.ikb(text="✕ Close", callback_data="help close", style=enums.ButtonStyle.DANGER),
            ]]
        else:
            rows = [
                [
                    self.ikb(text="🎧 Music & Playback", callback_data="help music", style=enums.ButtonStyle.PRIMARY),
                    self.ikb(text="🛡 Group Settings", callback_data="help group", style=enums.ButtonStyle.SUCCESS),
                ],
                [
                    self.ikb(text="⚙️ Bot Tools", callback_data="help tools", style=enums.ButtonStyle.SUCCESS),
                    self.ikb(text="👑 Owner / Sudo", callback_data="help sudo", style=enums.ButtonStyle.PRIMARY),
                ],
                [
                    self.ikb(text="✕ 𝖢ʟᴏsᴇ", callback_data="help close", style=enums.ButtonStyle.DANGER),
                ],
            ]
        return self.ikm(rows)

    def join_request_markup(self) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [
                self.ikb(
                    text="♫ 𝖮ᴘᴇɴ 𝖬ᴜsɪᴄ 𝖠ᴘᴘ",
                    web_app=types.WebAppInfo(url=config.MUSIC_APP_URL),
                    style=enums.ButtonStyle.SUCCESS,
                )
            ],
            [
                self.ikb(
                    text="➕ 𝖠ᴅᴅ 𝖹ᴇᴠᴏʀᴀX ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ",
                    url=f"https://t.me/{app.username}?startgroup=true",
                    style=enums.ButtonStyle.PRIMARY,
                )
            ],
            [
                self.ikb(
                    text="𝖲ᴜᴘᴘᴏʀᴛ",
                    url=config.SUPPORT_CHAT,
                    style=enums.ButtonStyle.SUCCESS,
                ),
                self.ikb(
                    text="𝖣ᴇᴠᴇʟᴏᴘᴇʀ",
                    url=f"https://t.me/{config.OWNER_USERNAME.lstrip('@')}",
                    style=enums.ButtonStyle.PRIMARY,
                ),
            ],
        ])

    def lang_markup(self, _lang: str) -> types.InlineKeyboardMarkup:
        langs = lang.get_languages()

        buttons = [
            self.ikb(
                text=f"{name} ({code}) {'✔️' if code == _lang else ''}",
                callback_data=f"lang_change {code}",
                style=enums.ButtonStyle.SUCCESS if code == _lang else enums.ButtonStyle.DEFAULT,
            )
            for code, name in langs.items()
        ]
        rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
        return self.ikm(rows)

    def ping_markup(self, text: str) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text=text, url=config.SUPPORT_CHAT, style=enums.ButtonStyle.SUCCESS)]])

    def play_queued(
        self, chat_id: int, item_id: str, _text: str
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text=_text, callback_data=f"controls force {chat_id} {item_id}",
                        style=enums.ButtonStyle.DANGER,
                    )
                ]
            ]
        )

    def autoplay_markup(self, chat_id: int) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [[
                self.ikb(
                    text="ENABLE",
                    callback_data=f"autoplay enable {chat_id}",
                    style=enums.ButtonStyle.PRIMARY,
                ),
                self.ikb(
                    text="DISABLE",
                    callback_data=f"autoplay disable {chat_id}",
                    style=enums.ButtonStyle.DANGER,
                ),
            ]]
        )

    def queue_markup(
        self, chat_id: int, _text: str, playing: bool
    ) -> types.InlineKeyboardMarkup:
        _action = "pause" if playing else "resume"
        return self.ikm(
            [[self.ikb(text=_text, callback_data=f"controls {_action} {chat_id} q", style=enums.ButtonStyle.SUCCESS if playing else enums.ButtonStyle.PRIMARY)]]
        )

    def settings_markup(
        self, lang: dict, admin_only: bool, cmd_delete: bool, language: str, chat_id: int
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text=lang["play_mode"] + " ➜",
                        callback_data="settings",
                    ),
                    self.ikb(text=admin_only, callback_data="settings play", style=enums.ButtonStyle.SUCCESS if admin_only else enums.ButtonStyle.DEFAULT),
                ],
                [
                    self.ikb(
                        text=lang["cmd_delete"] + " ➜",
                        callback_data="settings",
                    ),
                    self.ikb(text=cmd_delete, callback_data="settings delete", style=enums.ButtonStyle.SUCCESS if cmd_delete else enums.ButtonStyle.DEFAULT),
                ],
                [
                    self.ikb(
                        text=lang["language"] + " ➜",
                        callback_data="settings",
                    ),
                    self.ikb(text=lang_codes[language], callback_data="language", style=enums.ButtonStyle.PRIMARY),
                ],
            ]
        )

    def start_key(
        self, lang: dict, private: bool = False
    ) -> types.InlineKeyboardMarkup:
        rows = []
        if private:
            rows.append([
                self.ikb(
                    text="♫ 𝖮ᴘᴇɴ 𝖬ᴜsɪᴄ 𝖠ᴘᴘ",
                    web_app=types.WebAppInfo(url=config.MUSIC_APP_URL),
                    style=enums.ButtonStyle.SUCCESS,
                )
            ])
        rows.extend([
            [
                self.ikb(
                    text="➕ 𝖠ᴅᴅ 𝖹ᴇᴠᴏʀᴀX ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ",
                    url=f"https://t.me/{app.username}?startgroup=true",
                    style=enums.ButtonStyle.SUCCESS,
                )
            ],
            [
                self.ikb(
                    text="📖 𝖮ᴘᴇɴ 𝖢ᴏᴍᴍᴀɴᴅ 𝖢ᴇɴᴛᴇʀ",
                    callback_data="help",
                    style=enums.ButtonStyle.PRIMARY,
                )
            ],
            [
                self.ikb(text="🌐 𝖫ᴀɴɢ", callback_data="language", style=enums.ButtonStyle.SUCCESS),
                self.ikb(text="𝖲ᴜᴘᴘᴏʀᴛ", url=config.SUPPORT_CHAT, style=enums.ButtonStyle.PRIMARY),
                self.ikb(
                    text="Developer ↗",
                    url=f"https://t.me/{config.OWNER_USERNAME.lstrip('@')}",
                    style=enums.ButtonStyle.SUCCESS,
                ),
            ],
        ])
        return self.ikm(rows)

    def yt_key(self, link: str) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(text="❐", copy_text=link),
                    self.ikb(text="Youtube", url=link),
                ],
            ]
        )
