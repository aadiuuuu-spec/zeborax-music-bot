# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import html
import re

from pyrogram import enums, types
from pyrogram.errors import MessageNotModified

from anony import app, config, lang, logger
from anony.core.lang import lang_codes


class Inline:
    def __init__(self):
        self.ikm = types.InlineKeyboardMarkup
        self.ikb = types.InlineKeyboardButton

    @staticmethod
    def _button_style(button) -> str | None:
        style = getattr(button, "style", None)
        name = getattr(style, "name", str(style or "default")).lower()
        if name.startswith("buttonstyle."):
            name = name.split(".", 1)[1]
        return name if name in {"primary", "success", "danger", "link"} else None

    @classmethod
    def _keyboard_html(cls, markup: types.InlineKeyboardMarkup) -> str | None:
        """Convert supported inline buttons to Telegram's native Rich Message rows.

        Unknown button types fall back to the original inline keyboard instead
        of silently dropping a working action.
        """
        rows = getattr(markup, "inline_keyboard", None)
        if not rows or len(rows) > 10:
            return None

        rendered_rows = []
        for row in rows:
            if not row or len(row) > 8:
                return None
            rendered_buttons = []
            for button in row:
                label = html.escape(str(getattr(button, "text", "") or ""), quote=False)
                if not label:
                    return None

                kind = None
                attrs = {}
                callback_data = getattr(button, "callback_data", None)
                if callback_data is not None:
                    kind = "callback_data"
                    if isinstance(callback_data, bytes):
                        callback_data = callback_data.decode("utf-8", "replace")
                    attrs["data"] = callback_data
                elif getattr(button, "url", None):
                    kind = "url"
                    attrs["url"] = button.url
                elif getattr(button, "web_app", None):
                    kind = "web_app"
                    attrs["url"] = button.web_app.url
                elif getattr(button, "login_url", None):
                    kind = "login_url"
                    login = button.login_url
                    attrs["url"] = login.url
                    if getattr(login, "forward_text", None):
                        attrs["forward-text"] = login.forward_text
                    if getattr(login, "request_write_access", False):
                        attrs["request-write-access"] = None
                elif getattr(button, "user_id", None):
                    kind = "url"
                    attrs["url"] = f"tg://user?id={int(button.user_id)}"
                elif getattr(button, "switch_inline_query", None) is not None:
                    kind = "switch_inline_query"
                    attrs["query"] = button.switch_inline_query
                elif getattr(button, "switch_inline_query_current_chat", None) is not None:
                    kind = "switch_inline_query_current_chat"
                    attrs["query"] = button.switch_inline_query_current_chat
                elif getattr(button, "switch_inline_query_chosen_chat", None):
                    kind = "switch_inline_query_chosen_chat"
                    chosen = button.switch_inline_query_chosen_chat
                    attrs["query"] = getattr(chosen, "query", "")
                    for field, attr in (
                        ("allow_user_chats", "allow-user-chats"),
                        ("allow_bot_chats", "allow-bot-chats"),
                        ("allow_group_chats", "allow-group-chats"),
                        ("allow_channel_chats", "allow-channel-chats"),
                    ):
                        if getattr(chosen, field, False):
                            attrs[attr] = None
                elif getattr(button, "copy_text", None):
                    kind = "copy_text"
                    copy = button.copy_text
                    attrs["text"] = getattr(copy, "text", copy)
                elif getattr(button, "disabled", None):
                    kind = "disabled"
                else:
                    # Pay/game and future button types must keep their old markup.
                    return None

                style = cls._button_style(button)
                if style:
                    attrs["style"] = style
                attr_text = "".join(
                    f' {key}="{html.escape(str(value), quote=True)}"'
                    if value is not None else f" {key}"
                    for key, value in attrs.items()
                )
                rendered_buttons.append(
                    f'<tg-button type="{kind}"{attr_text}>{label}</tg-button>'
                )

            rendered_rows.append(
                '<tg-button-row align="center">'
                + "".join(rendered_buttons)
                + "</tg-button-row>"
            )
        return "".join(rendered_rows)

    @staticmethod
    def _with_keyboard(rich_html: str, keyboard_html: str) -> str:
        """Append native Rich Message buttons without adding a quote wrapper."""
        content = str(rich_html or "").rstrip()
        return f"{content}<hr/>{keyboard_html}"

    @staticmethod
    def _rich(
        text: str,
        expandable: bool = False,
        media: list[types.InputRichMessageMedia] | None = None,
    ) -> types.InputRichMessage:
        """Build a structured native Telegram Rich Message."""
        text = str(text or "")
        structural_tags = (
            "<blockquote", "<h1", "<h2", "<h3", "<h4", "<h5", "<h6",
            "<p", "<details", "<hr", "<img", "<video", "<audio",
            "<figure", "<table", "<ul", "<ol", "<pre", "<tg-button-row",
        )
        if expandable and not any(tag in text.lower() for tag in structural_tags):
            text = f"<blockquote expandable>{text}</blockquote>"
        return types.InputRichMessage(html=text, media=media)

    @staticmethod
    def _legacy_text(text: str) -> str:
        """Reduce Rich Message HTML to safe readable text for older-client/API fallback."""
        text = str(text or "")
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"<li(?:\s+[^>]*)?>", "• ", text, flags=re.IGNORECASE)
        text = re.sub(
            r"</(?:h[1-6]|p|blockquote|details|summary|footer|li|ul|ol|pre|figure)>",
            "\n",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"<[^>]+>", "", text)
        return html.unescape(text).strip() or " "

    async def rich_reply(
        self, message: types.Message, text: str,
        reply_markup: types.InlineKeyboardMarkup = None,
        expandable: bool = False,
        native_buttons: bool = True,
        media: list[types.InputRichMessageMedia] | None = None,
        fallback: bool = True,
    ) -> types.Message | None:
        """Reply with a native Rich Message and optionally native rich buttons."""
        rich = self._rich(text, expandable, media)
        markup = reply_markup
        if native_buttons and reply_markup:
            keyboard = self._keyboard_html(reply_markup)
            if keyboard:
                rich = self._rich(
                    self._with_keyboard(rich.html, keyboard),
                    expandable,
                    media,
                )
                markup = None
        try:
            return await message.reply_rich(rich_message=rich, reply_markup=markup)
        except Exception as exc:
            logger.warning(f"Rich reply failed: {exc}")
            if not fallback:
                raise
            return await message.reply_text(
                self._legacy_text(text),
                reply_markup=reply_markup,
                quote=True,
            )

    async def rich_edit(
        self, message: types.Message, text: str,
        reply_markup: types.InlineKeyboardMarkup = None,
        expandable: bool = False,
        native_buttons: bool = True,
        media: list[types.InputRichMessageMedia] | None = None,
        fallback: bool = True,
    ) -> types.Message | None:
        """Edit a message into the same native Rich Message layout."""
        rich = self._rich(text, expandable, media)
        markup = reply_markup
        if native_buttons and reply_markup:
            keyboard = self._keyboard_html(reply_markup)
            if keyboard:
                rich = self._rich(
                    self._with_keyboard(rich.html, keyboard),
                    expandable,
                    media,
                )
                markup = None
        try:
            return await message.edit_text(rich_message=rich, reply_markup=markup)
        except MessageNotModified:
            # Telegram reports this when the card and keyboard already match.
            # Treat it as a successful no-op instead of logging a false failure.
            return message
        except Exception as exc:
            logger.warning(f"Rich edit failed: {exc}")
            if not fallback:
                raise
            return await message.edit_text(
                self._legacy_text(text),
                reply_markup=reply_markup,
            )

    async def rich_send(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: types.InlineKeyboardMarkup = None,
        expandable: bool = False,
        native_buttons: bool = True,
        media: list[types.InputRichMessageMedia] | None = None,
        fallback: bool = True,
        **kwargs,
    ) -> types.Message:
        """Send a Rich Message to a chat without requiring a source message."""
        rich = self._rich(text, expandable, media)
        markup = reply_markup
        if native_buttons and reply_markup:
            keyboard = self._keyboard_html(reply_markup)
            if keyboard:
                rich = self._rich(
                    self._with_keyboard(rich.html, keyboard),
                    expandable,
                    media,
                )
                markup = None
        try:
            return await app.send_rich_message(
                chat_id=chat_id,
                rich_message=rich,
                reply_markup=markup,
                **kwargs,
            )
        except Exception as exc:
            logger.warning(f"Rich send failed: {exc}")
            if not fallback:
                raise
            return await app.send_message(
                chat_id=chat_id,
                text=self._legacy_text(text),
                reply_markup=reply_markup,
                **kwargs,
            )

    async def prepare_rich_photo(
        self, chat_id: int, photo: str, media_id: str
    ):
        """Upload artwork first, then attach its Telegram file reference to a Rich Message."""
        uploaded = await app.send_photo(
            chat_id=chat_id,
            photo=photo,
            disable_notification=True,
        )
        file_id = uploaded.photo[-1].file_id
        media = types.InputRichMessageMedia(
            id=media_id,
            media=types.InputMediaPhoto(media=file_id),
        )
        return media, uploaded

    async def prepare_rich_video(
        self, chat_id: int, video: str, media_id: str
    ):
        """Upload a video first, then attach its Telegram file reference to a Rich Message."""
        uploaded = await app.send_video(
            chat_id=chat_id,
            video=video,
            disable_notification=True,
            supports_streaming=True,
        )
        if not uploaded or not uploaded.video:
            raise RuntimeError("Telegram did not return an uploaded video file.")
        media = types.InputRichMessageMedia(
            id=media_id,
            media=types.InputMediaVideo(media=uploaded.video.file_id),
        )
        return media, uploaded

    @staticmethod
    async def delete_temporary_upload(message) -> None:
        if message:
            try:
                await message.delete()
            except Exception:
                pass

    def cancel_dl(self, text) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text="×  " + text, callback_data="cancel_dl")]])

    @staticmethod
    def _progress_label(elapsed: float, total: float) -> str:
        """Build the compact Shizu-style timeline with a moving outline heart."""
        def clock(seconds):
            seconds = max(int(seconds or 0), 0)
            minutes, seconds = divmod(seconds, 60)
            hours, minutes = divmod(minutes, 60)
            return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

        if total <= 0:
            return f"{clock(elapsed)} ━━━♡━━━━ LIVE"

        elapsed = min(max(float(elapsed or 0), 0), float(total))
        width = 10
        position = min(int((elapsed / total) * width), width - 1)
        bar = "━" * position + "♡" + "━" * (width - position - 1)
        return f"{clock(elapsed)} {bar} {clock(total)}"

    def controls(
        self,
        chat_id: int,
        status: str = None,
        timer: str = None,
        remove: bool = False,
        playing: bool = True,
        autoplay: bool = False,
        elapsed: float = 0,
        total: float = 0,
        style_tick: int = 0,
    ) -> types.InlineKeyboardMarkup:
        """Build a clean symbol-led player with a prominent full-width close row."""
        if remove:
            return self.ikm([])

        palette = (
            enums.ButtonStyle.PRIMARY,
            enums.ButtonStyle.SUCCESS,
            enums.ButtonStyle.DANGER,
        )
        tick = int(style_tick or 0) % len(palette)
        progress_style = palette[tick]
        action_style = palette[(tick + 1) % len(palette)]
        secondary_style = palette[(tick + 2) % len(palette)]

        return self.ikm([
            [
                self.ikb(
                    text=self._progress_label(elapsed, total),
                    callback_data="player_progress",
                    style=progress_style,
                ),
            ],
            [
                self.ikb(
                    text="Ⅱ  PAUSE" if playing else "▷  RESUME",
                    callback_data=f"controls {'pause' if playing else 'resume'} {chat_id}",
                    style=action_style,
                ),
                self.ikb(
                    text="»  SKIP",
                    callback_data=f"controls skip {chat_id}",
                    style=secondary_style,
                ),
                self.ikb(
                    text="□  STOP",
                    callback_data=f"controls stop {chat_id}",
                    style=progress_style,
                ),
            ],
            [
                self.ikb(
                    text="\u2800" * 5 + ("✦ AUTOPLAY: ON" if autoplay else "✦ AUTOPLAY: OFF") + "\u2800" * 5,
                    callback_data=f"autoplay toggle {chat_id}",
                    style=progress_style,
                ),
            ],
            [
                self.ikb(
                    text="\u2800" * 4 + "⤨ SHUFFLE" + "\u2800" * 4,
                    callback_data=f"controls shuffle {chat_id}",
                    style=secondary_style,
                ),
                self.ikb(
                    text="\u2800" * 4 + "♡ SAVE" + "\u2800" * 4,
                    callback_data=f"favorites save {chat_id}",
                    style=action_style,
                ),
            ],
            [
                self.ikb(
                    text="\u2800" * 5 + "× CLOSE PLAYER" + "\u2800" * 5,
                    callback_data="player close",
                    style=palette[(tick + 2) % len(palette)],
                ),
            ],
        ])

    def help_markup(
        self, _lang: dict, back: bool = False
    ) -> types.InlineKeyboardMarkup:
        if back:
            rows = [[
                self.ikb(text="‹  BACK", callback_data="help back", style=enums.ButtonStyle.PRIMARY),
                self.ikb(text="×  CLOSE", callback_data="help close", style=enums.ButtonStyle.DANGER),
                self.ikb(text="⌂  HOME", callback_data="help back", style=enums.ButtonStyle.SUCCESS),
            ]]
        else:
            rows = [
                [
                    self.ikb(text="❍  MUSIC & PLAYBACK", callback_data="help music", style=enums.ButtonStyle.PRIMARY),
                    self.ikb(text="❍  GROUP SETTINGS", callback_data="help group", style=enums.ButtonStyle.SUCCESS),
                ],
                [
                    self.ikb(text="❍  BOT TOOLS", callback_data="help tools", style=enums.ButtonStyle.SUCCESS),
                    self.ikb(text="❍  OWNER / SUDO", callback_data="help sudo", style=enums.ButtonStyle.PRIMARY),
                ],
                [
                    self.ikb(text="❍  PERSONAL PLAYLISTS", callback_data="help playlists", style=enums.ButtonStyle.PRIMARY),
                    self.ikb(text="❍  BUSINESS CENTER", callback_data="biz:open", style=enums.ButtonStyle.SUCCESS),
                ],
                [
                    self.ikb(text="❍  COMMUNITY & UTILITIES", callback_data="help community", style=enums.ButtonStyle.SUCCESS),
                ],
                [self.ikb(text="×  CLOSE", callback_data="help close", style=enums.ButtonStyle.DANGER)],
            ]
        return self.ikm(rows)

    def help_music_markup(self) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [self.ikb(text="▷  PLAY", callback_data="help music_play", style=enums.ButtonStyle.PRIMARY)],
            [self.ikb(text="❍  QUEUE & SAVED TRACKS", callback_data="help music_queue", style=enums.ButtonStyle.SUCCESS)],
            [self.ikb(text="❍  PLAYER CONTROLS", callback_data="help music_controls", style=enums.ButtonStyle.PRIMARY)],
            [
                self.ikb(text="‹  BACK", callback_data="help back", style=enums.ButtonStyle.PRIMARY),
                self.ikb(text="×  CLOSE", callback_data="help close", style=enums.ButtonStyle.DANGER),
                self.ikb(text="⌂  HOME", callback_data="help back", style=enums.ButtonStyle.SUCCESS),
            ],
        ])

    def help_sections_markup(self, category: str) -> types.InlineKeyboardMarkup:
        sections = {
            "group": [
                ("❍  PLAYBACK ACCESS", "help group_playback"),
                ("❍  VOICE CHAT & JOIN REQUESTS", "help group_voice"),
            ],
            "tools": [
                ("❍  GETTING STARTED", "help tools_start"),
                ("◎  LANGUAGE", "help tools_language"),
                ("❍  STATUS & STATS", "help tools_status"),
            ],
            "community": [
                ("❍  MEMBER FEATURES", "help community_members"),
                ("❍  IMAGE & TEXT TOOLS", "help community_media"),
                ("❍  GROUP UTILITIES", "help community_access"),
            ],
            "sudo": [
                ("❍  SUDO MANAGEMENT", "help sudo_management"),
                ("❍  BROADCAST & SERVICE", "help sudo_service"),
                ("⊘  BLACKLIST", "help sudo_blacklist"),
                ("❍  OWNER-ONLY TOOLS", "help sudo_owner"),
            ],
        }
        rows = [
            [self.ikb(text=label, callback_data=callback, style=enums.ButtonStyle.PRIMARY)]
            for label, callback in sections.get(category, [])
        ]
        rows.append([
            self.ikb(text="‹  BACK", callback_data="help back", style=enums.ButtonStyle.PRIMARY),
            self.ikb(text="×  CLOSE", callback_data="help close", style=enums.ButtonStyle.DANGER),
            self.ikb(text="⌂  HOME", callback_data="help back", style=enums.ButtonStyle.SUCCESS),
        ])
        return self.ikm(rows)

    def help_subsection_markup(self, parent: str) -> types.InlineKeyboardMarkup:
        return self.ikm([[
            self.ikb(text="‹  BACK", callback_data=f"help {parent}", style=enums.ButtonStyle.PRIMARY),
            self.ikb(text="×  CLOSE", callback_data="help close", style=enums.ButtonStyle.DANGER),
            self.ikb(text="⌂  HOME", callback_data="help back", style=enums.ButtonStyle.SUCCESS),
        ]])


    def help_music_page_markup(self) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [
                self.ikb(text="‹  BACK", callback_data="help music", style=enums.ButtonStyle.PRIMARY),
                self.ikb(text="×  CLOSE", callback_data="help close", style=enums.ButtonStyle.DANGER),
                self.ikb(text="⌂  HOME", callback_data="help back", style=enums.ButtonStyle.SUCCESS),
            ],
        ])

    def join_request_markup(self) -> types.InlineKeyboardMarkup:
        return self.ikm([
            [
                self.ikb(
                    text="▷  MUSIC APP",
                    web_app=types.WebAppInfo(url=config.MUSIC_APP_URL),
                    style=enums.ButtonStyle.SUCCESS,
                )
            ],
            [
                self.ikb(
                    text="＋  ADD TO GROUP",
                    url=f"https://t.me/{app.username}?startgroup=true",
                    style=enums.ButtonStyle.PRIMARY,
                )
            ],
            [
                self.ikb(
                    text="✦  SUPPORT",
                    url=config.SUPPORT_CHAT,
                    style=enums.ButtonStyle.SUCCESS,
                ),
                self.ikb(
                    text="✧  DEVELOPER",
                    url=f"https://t.me/{config.OWNER_USERNAME.lstrip('@')}",
                    style=enums.ButtonStyle.PRIMARY,
                ),
            ],
        ])

    def lang_markup(self, _lang: str) -> types.InlineKeyboardMarkup:
        langs = lang.get_languages()

        buttons = [
            self.ikb(
                text=f"❍  {name} ({code}) {'✓' if code == _lang else ''}",
                callback_data=f"lang_change {code}",
                style=enums.ButtonStyle.SUCCESS if code == _lang else enums.ButtonStyle.DEFAULT,
            )
            for code, name in langs.items()
        ]
        rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
        return self.ikm(rows)

    def ping_markup(self, text: str) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text="✦  " + text, url=config.SUPPORT_CHAT, style=enums.ButtonStyle.SUCCESS)]])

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
                    text="▷  ENABLE",
                    callback_data=f"autoplay enable {chat_id}",
                    style=enums.ButtonStyle.PRIMARY,
                ),
                self.ikb(
                    text="□  DISABLE",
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
            [[self.ikb(text=("Ⅱ  " if playing else "▷  ") + _text, callback_data=f"controls {_action} {chat_id} q", style=enums.ButtonStyle.SUCCESS if playing else enums.ButtonStyle.PRIMARY)]]
        )

    def settings_markup(
        self, lang: dict, admin_only: bool, cmd_delete: bool, language: str, chat_id: int
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text="❍  " + lang["play_mode"] + "  ›",
                        callback_data="settings",
                    ),
                    self.ikb(text=("●  " if admin_only else "○  ") + str(admin_only), callback_data="settings play", style=enums.ButtonStyle.SUCCESS if admin_only else enums.ButtonStyle.DEFAULT),
                ],
                [
                    self.ikb(
                        text="❍  " + lang["cmd_delete"] + "  ›",
                        callback_data="settings",
                    ),
                    self.ikb(text=("●  " if cmd_delete else "○  ") + str(cmd_delete), callback_data="settings delete", style=enums.ButtonStyle.SUCCESS if cmd_delete else enums.ButtonStyle.DEFAULT),
                ],
                [
                    self.ikb(
                        text="❍  " + lang["language"] + "  ›",
                        callback_data="settings",
                    ),
                    self.ikb(text="◎  " + lang_codes[language], callback_data="language", style=enums.ButtonStyle.PRIMARY),
                ],
            ]
        )

    def start_key(
        self, lang: dict, private: bool = False
    ) -> types.InlineKeyboardMarkup:
        """Build the start menu using a consistent, minimal symbol set."""
        rows = []
        if private:
            rows.append([
                self.ikb(
                    text="▷  MUSIC APP",
                    web_app=types.WebAppInfo(url=config.MUSIC_APP_URL),
                    style=enums.ButtonStyle.PRIMARY,
                ),
                self.ikb(
                    text="✦  BUSINESS CENTER",
                    callback_data="biz:open",
                    style=enums.ButtonStyle.SUCCESS,
                ),
            ])
        rows.extend([
            [
                self.ikb(
                    text="＋  ADD TO GROUP",
                    url=f"https://t.me/{app.username}?startgroup=true",
                    style=enums.ButtonStyle.SUCCESS,
                )
            ],
            [
                self.ikb(
                    text="≡  COMMANDS",
                    callback_data="help",
                    style=enums.ButtonStyle.PRIMARY,
                ),
                self.ikb(
                    text="◎  LANGUAGE",
                    callback_data="language",
                    style=enums.ButtonStyle.DEFAULT,
                ),
            ],
            [
                self.ikb(
                    text="✦  SUPPORT",
                    url=config.SUPPORT_CHAT,
                    style=enums.ButtonStyle.SUCCESS,
                ),
                self.ikb(
                    text="✧  DEVELOPER",
                    url=f"https://t.me/{config.OWNER_USERNAME.lstrip('@')}",
                    style=enums.ButtonStyle.DEFAULT,
                ),
            ],
        ])
        return self.ikm(rows)

    def yt_key(self, link: str) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(text="❐", copy_text=link),
                    self.ikb(text="▷  YOUTUBE", url=link),
                ],
            ]
        )
