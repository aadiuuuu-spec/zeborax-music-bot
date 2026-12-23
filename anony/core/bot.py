# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import pyrogram

from anony import config, logger
from anony.user_text import user_mention


class Bot(pyrogram.Client):
    def __init__(self):
        super().__init__(
            name="anony",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            bot_token=config.BOT_TOKEN,
            parse_mode=pyrogram.enums.ParseMode.HTML,
            max_concurrent_transmissions=7,
            link_preview_options=pyrogram.types.LinkPreviewOptions(is_disabled=True),
        )
        self.owner = config.OWNER_ID
        self.logger = config.LOGGER_ID
        self.bl_users = pyrogram.filters.user()
        self.sudoers = pyrogram.filters.user(self.owner)

    async def _register_command_menu(self):
        """Register public commands with the original small-caps style."""
        public_commands = [
            ("start", "Sᴛᴀʀᴛ ᴛʜᴇ ᴍᴜsɪᴄ ʙᴏᴛ"),
            ("help", "Sʜᴏᴡ ʜᴇʟᴘ ᴀɴᴅ ᴄᴏᴍᴍᴀɴᴅ ᴄᴀᴛᴇɢᴏʀɪᴇs"),
            ("business", "Oᴘᴇɴ ᴛʜᴇ Tᴇʟᴇɢʀᴀᴍ Bᴜsɪɴᴇss Cᴇɴᴛᴇʀ"),
            ("play", "Pʟᴀʏ ᴀ sᴏɴɢ ᴏʀ ᴀᴜᴅɪᴏ ʟɪɴᴋ"),
            ("song", "Sᴇᴀʀᴄʜ ᴍᴜʟᴛɪᴘʟᴇ ᴛʀᴀᴄᴋs ᴀɴᴅ ᴏᴘᴇɴ ᴀ ʀᴇsᴜʟᴛ"),
            ("favs", "Oᴘᴇɴ ʏᴏᴜʀ ᴘᴇʀsᴏɴᴀʟ ᴍᴜsɪᴄ ʟɪʙʀᴀʀʏ"),
            ("playfav", "Pʟᴀʏ ᴀ ᴛʀᴀᴄᴋ ꜰʀᴏᴍ ʏᴏᴜʀ ꜰᴀᴠᴏʀɪᴛᴇs"),
            ("unfav", "Rᴇᴍᴏᴠᴇ ᴀ ᴛʀᴀᴄᴋ ꜰʀᴏᴍ ʏᴏᴜʀ ꜰᴀᴠᴏʀɪᴛᴇs"),
            ("pcreate", "Cʀᴇᴀᴛᴇ ᴀ ᴘᴇʀsᴏɴᴀʟ ᴘʟᴀʏʟɪsᴛ"),
            ("padd", "Aᴅᴅ ᴀ ᴛʀᴀᴄᴋ ᴛᴏ ᴀ ᴘᴇʀsᴏɴᴀʟ ᴘʟᴀʏʟɪsᴛ"),
            ("pview", "Vɪᴇᴡ ʏᴏᴜʀ ᴘᴇʀsᴏɴᴀʟ ᴘʟᴀʏʟɪsᴛs"),
            ("pplay", "Aᴅᴅ ᴀ ᴘʟᴀʏʟɪsᴛ ᴛᴏ ᴛʜᴇ ǫᴜᴇᴜᴇ"),
            ("premove", "Rᴇᴍᴏᴠᴇ ᴀ ᴛʀᴀᴄᴋ ꜰʀᴏᴍ ᴀ ᴘʟᴀʏʟɪsᴛ"),
            ("pdelete", "Dᴇʟᴇᴛᴇ ᴀ ᴘᴇʀsᴏɴᴀʟ ᴘʟᴀʏʟɪsᴛ"),
            ("vplay", "Pʟᴀʏ ᴀ ᴠɪᴅᴇᴏ ɪɴ ᴛʜᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ"),
            ("cplay", "Pʟᴀʏ ᴀᴜᴅɪᴏ ɪɴ ᴀ ᴄʜᴀɴɴᴇʟ ʟɪᴠᴇ sᴛʀᴇᴀᴍ"),
            ("cvplay", "Pʟᴀʏ ᴠɪᴅᴇᴏ ɪɴ ᴀ ᴄʜᴀɴɴᴇʟ ʟɪᴠᴇ sᴛʀᴇᴀᴍ"),
            ("live", "Pʟᴀʏ ᴀ YᴏᴜTᴜʙᴇ ʟɪᴠᴇ sᴛʀᴇᴀᴍ ᴀs ᴀᴜᴅɪᴏ"),
            ("vlive", "Pʟᴀʏ ᴀ YᴏᴜTᴜʙᴇ ʟɪᴠᴇ sᴛʀᴇᴀᴍ ᴀs ᴠɪᴅᴇᴏ"),
            ("lyrics", "Lᴏᴏᴋ ᴜᴘ sᴏɴɢ ʟʏʀɪᴄs"),
            ("playing", "Sʜᴏᴡ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴘʟᴀʏʙᴀᴄᴋ"),
            ("favorites", "Oᴘᴇɴ ʏᴏᴜʀ sᴀᴠᴇᴅ ᴛʀᴀᴄᴋs"),
            ("speed", "Cʜᴀɴɢᴇ ᴀᴜᴅɪᴏ ᴘʟᴀʏʙᴀᴄᴋ sᴘᴇᴇᴅ"),
            ("playmode", "Cʜᴀɴɢᴇ ɢʀᴏᴜᴘ ᴘʟᴀʏʙᴀᴄᴋ ᴀᴄᴄᴇss"),
            ("remove", "Rᴇᴍᴏᴠᴇ ᴀ ᴛʀᴀᴄᴋ ғʀᴏᴍ ᴛʜᴇ ǫᴜᴇᴜᴇ"),
            ("skipto", "Jᴜᴍᴘ ᴛᴏ ᴀ ǫᴜᴇᴜᴇ ᴘᴏsɪᴛɪᴏɴ"),
            ("filter", "Aᴅᴅ ᴀ ɢʀᴏᴜᴘ ᴋᴇʏᴡᴏʀᴅ ᴀᴜᴛᴏ-ʀᴇᴘʟʏ"),
            ("unfilter", "Rᴇᴍᴏᴠᴇ ᴀ ɢʀᴏᴜᴘ ᴋᴇʏᴡᴏʀᴅ ғɪʟᴛᴇʀ"),
            ("filters", "Lɪsᴛ ɢʀᴏᴜᴘ ᴋᴇʏᴡᴏʀᴅ ғɪʟᴛᴇʀs"),
            ("sreply", "Sᴀᴠᴇ ᴀ ɢʀᴏᴜᴘ ǫᴜɪᴄᴋ ʀᴇᴘʟʏ"),
            ("getreply", "Sᴇɴᴅ ᴀ sᴀᴠᴇᴅ ɢʀᴏᴜᴘ ʀᴇᴘʟʏ"),
            ("replies", "Lɪsᴛ sᴀᴠᴇᴅ ɢʀᴏᴜᴘ ʀᴇᴘʟɪᴇs"),
            ("delreply", "Dᴇʟᴇᴛᴇ ᴀ sᴀᴠᴇᴅ ɢʀᴏᴜᴘ ʀᴇᴘʟʏ"),
            ("groupinfo", "Sʜᴏᴡ ɢʀᴏᴜᴘ ɪɴғᴏʀᴍᴀᴛɪᴏɴ"),
            ("admins", "Lɪsᴛ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs"),
            ("id", "Sʜᴏᴡ ᴄʜᴀᴛ ᴀɴᴅ ᴜsᴇʀ IDs"),
            ("nightmode", "Sᴄʜᴇᴅᴜʟᴇ ɢʀᴏᴜᴘ ʀᴇᴀᴅ-ᴏɴʟʏ ʜᴏᴜʀs"),
            ("purge", "Dᴇʟᴇᴛᴇ ᴀ ʀᴀɴɢᴇ ᴏғ ɢʀᴏᴜᴘ ᴍᴇssᴀɢᴇs"),
            ("ban", "Bᴀɴ ᴀ ɢʀᴏᴜᴘ ᴍᴇᴍʙᴇʀ"),
            ("unban", "Uɴʙᴀɴ ᴀ ɢʀᴏᴜᴘ ᴍᴇᴍʙᴇʀ"),
            ("promote", "Pʀᴏᴍᴏᴛᴇ ᴀ ɢʀᴏᴜᴘ ᴍᴇᴍʙᴇʀ"),
            ("demote", "Dᴇᴍᴏᴛᴇ ᴀ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴ"),
            ("weather", "Cʜᴇᴄᴋ ᴄᴜʀʀᴇɴᴛ ᴡᴇᴀᴛʜᴇʀ"),
            ("qr", "Gᴇɴᴇʀᴀᴛᴇ ᴀ QR ᴄᴏᴅᴇ"),
            ("tts", "Cᴏɴᴠᴇʀᴛ ᴛᴇxᴛ ᴛᴏ sᴘᴇᴇᴄʜ"),
            ("font", "Fᴏʀᴍᴀᴛ ᴛᴇxᴛ"),
            ("rps", "Pʟᴀʏ ʀᴏᴄᴋ ᴘᴀᴘᴇʀ sᴄɪssᴏʀs"),
            ("quiz", "Sᴛᴀʀᴛ ᴀ ᴛʀɪᴠɪᴀ ǫᴜɪᴢ"),
            ("answer", "Sᴜʙᴍɪᴛ ᴀ ǫᴜɪᴢ ᴀɴsᴡᴇʀ"),
            ("pause", "Pᴀᴜsᴇ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ sᴛʀᴇᴀᴍ"),
            ("resume", "Rᴇsᴜᴍᴇ ᴛʜᴇ ᴘᴀᴜsᴇᴅ sᴛʀᴇᴀᴍ"),
            ("skip", "Sᴋɪᴘ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ"),
            ("stop", "Sᴛᴏᴘ ᴘʟᴀʏʙᴀᴄᴋ ᴀɴᴅ ᴄʟᴇᴀʀ ᴛʜᴇ ǫᴜᴇᴜᴇ"),
            ("queue", "Sʜᴏᴡ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴍᴜsɪᴄ ǫᴜᴇᴜᴇ"),
            ("shuffle", "Sʜᴜꜰꜰʟᴇ ᴜᴘᴄᴏᴍɪɴɢ ᴛʀᴀᴄᴋs"),
            ("move", "Rᴇᴏʀᴅᴇʀ ᴜᴘᴄᴏᴍɪɴɢ ǫᴜᴇᴜᴇ ᴛʀᴀᴄᴋs"),
            ("clearqueue", "Cʟᴇᴀʀ ᴜᴘᴄᴏᴍɪɴɢ ǫᴜᴇᴜᴇᴅ ᴛʀᴀᴄᴋs"),
            ("voteskip", "Vᴏᴛᴇ ᴛᴏ sᴋɪᴘ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ"),
            ("joinreq", "Tᴜʀɴ ᴊᴏɪɴ ʀᴇǫᴜᴇsᴛ ᴘʀɪᴠᴀᴛᴇ ᴍᴇssᴀɢᴇs ᴏɴ ᴏʀ ᴏꜰꜰ"),
            ("vclogger", "Eɴᴀʙʟᴇ ᴏʀ ᴅɪsᴀʙʟᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ʟᴏɢɢᴇʀ"),
            ("loop", "Sᴇᴛ ᴏʀ ᴅɪsᴀʙʟᴇ ᴛʀᴀᴄᴋ ʟᴏᴏᴘɪɴɢ"),
            ("seek", "Sᴇᴇᴋ ꜰᴏʀᴡᴀʀᴅ ɪɴ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ"),
            ("seekback", "Sᴇᴇᴋ ʙᴀᴄᴋᴡᴀʀᴅ ɪɴ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ"),
            ("autoplay", "Eɴᴀʙʟᴇ, ᴅɪsᴀʙʟᴇ, ᴏʀ ᴄʜᴇᴄᴋ ᴀᴜᴛᴏᴘʟᴀʏ"),
            ("ping", "Cʜᴇᴄᴋ ʙᴏᴛ ʀᴇsᴘᴏɴsᴇ ᴀɴᴅ sʏsᴛᴇᴍ sᴛᴀᴛᴜs"),
            ("stats", "Sʜᴏᴡ ʙᴏᴛ sᴛᴀᴛɪsᴛɪᴄs"),
            ("lang", "Cʜᴀɴɢᴇ ᴛʜᴇ ᴄʜᴀᴛ ʟᴀɴɢᴜᴀɢᴇ"),
            ("afk", "Sᴇᴛ ᴏʀ ᴄʟᴇᴀʀ ʏᴏᴜʀ ᴀᴡᴀʏ sᴛᴀᴛᴜs"),
            ("karma", "Eɴᴀʙʟᴇ ᴏʀ ᴅɪsᴀʙʟᴇ ɢʀᴏᴜᴘ ᴋᴀʀᴍᴀ"),
            ("karmastat", "Vɪᴇᴡ ɢʀᴏᴜᴘ ᴋᴀʀᴍᴀ sᴛᴀᴛs"),
            ("tagall", "Mᴇɴᴛɪᴏɴ ᴜᴘ ᴛᴏ 500 ɢʀᴏᴜᴘ ᴍᴇᴍʙᴇʀs ᴀғᴛᴇʀ ᴀᴅᴍɪɴ ᴄᴏɴғɪʀᴍᴀᴛɪᴏɴ"),
            ("tagstop", "Cᴀɴᴄᴇʟ ᴀ ʀᴜɴɴɪɴɢ ᴛᴀɢɢɪɴɢ ᴛᴀsᴋ"),
            ("vctag", "Mᴇɴᴛɪᴏɴ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ᴘᴀʀᴛɪᴄɪᴘᴀɴᴛs"),
            ("welcome", "Tᴜʀɴ ɢʀᴏᴜᴘ ᴡᴇʟᴄᴏᴍᴇ ᴍᴇssᴀɢᴇs ᴏɴ ᴏʀ ᴏғғ"),
            ("givelink", "Gᴇɴᴇʀᴀᴛᴇ ᴛʜᴇ ɢʀᴏᴜᴘ ɪɴᴠɪᴛᴇ ʟɪɴᴋ"),
            ("mmf", "Cʀᴇᴀᴛᴇ ᴀ ᴍᴇᴍᴇ ғʀᴏᴍ ᴀ ʀᴇᴘʟɪᴇᴅ ɪᴍᴀɢᴇ"),
            ("write", "Cᴏɴᴠᴇʀᴛ ᴛᴇxᴛ ɪɴᴛᴏ ᴀ ʜᴀɴᴅᴡʀɪᴛᴛᴇɴ ɪᴍᴀɢᴇ"),
            ("tr", "Tʀᴀɴsʟᴀᴛᴇ ᴀ ʀᴇᴘʟɪᴇᴅ ᴍᴇssᴀɢᴇ"),
            ("upscale", "Eɴʜᴀɴᴄᴇ ᴀ ᴘʜᴏᴛᴏ ᴀᴛ 2× ʀᴇsᴏʟᴜᴛɪᴏɴ"),
        ]
        business_commands = [
            ("business", "Oᴘᴇɴ ᴛʜᴇ Tᴇʟᴇɢʀᴀᴍ Bᴜsɪɴᴇss Cᴇɴᴛᴇʀ"),
            ("biz", "Aʟɪᴀs ꜰᴏʀ ᴛʜᴇ Bᴜsɪɴᴇss Cᴇɴᴛᴇʀ"),
            ("autoreply", "Tᴜʀɴ ʙᴜsɪɴᴇss ᴀᴜᴛᴏ-ʀᴇᴘʟʏ ᴏɴ ᴏʀ ᴏꜰꜰ"),
            ("setreply", "Sᴇᴛ ʏᴏᴜʀ ʙᴜsɪɴᴇss ᴀᴜᴛᴏ-ʀᴇᴘʟʏ ᴛᴇxᴛ"),
            ("resetreply", "Rᴇsᴇᴛ ʏᴏᴜʀ ʙᴜsɪɴᴇss ᴀᴜᴛᴏ-ʀᴇᴘʟʏ ᴛᴇxᴛ"),
            ("bizgreeting", "Sᴇᴛ ᴀ ᴏɴᴇ-ᴛɪᴍᴇ ɴᴇᴡ-ᴄᴜsᴛᴏᴍᴇʀ ɢʀᴇᴇᴛɪɴɢ"),
            ("bizaway", "Sᴇᴛ ʏᴏᴜʀ ᴀᴡᴀʏ ʀᴇsᴘᴏɴsᴇ"),
            ("bizhours", "Sᴇᴛ ʏᴏᴜʀ ᴡᴏʀᴋɪɴɢ ʜᴏᴜʀs ɪɴ UTC"),
            ("bizrule", "Aᴅᴅ ᴀ ᴋᴇʏᴡᴏʀᴅ ᴀᴜᴛᴏ-ʀᴇᴘʟʏ ʀᴜʟᴇ"),
            ("bizrules", "Vɪᴇᴡ sᴀᴠᴇᴅ ᴋᴇʏᴡᴏʀᴅ ʀᴜʟᴇs"),
            ("bizdelrule", "Dᴇʟᴇᴛᴇ ᴀ ᴋᴇʏᴡᴏʀᴅ ʀᴜʟᴇ"),
            ("bizquick", "Sᴀᴠᴇ ᴀ ʀᴇᴜsᴀʙʟᴇ ǫᴜɪᴄᴋ ʀᴇᴘʟʏ"),
            ("bizquicks", "Vɪᴇᴡ sᴀᴠᴇᴅ ǫᴜɪᴄᴋ ʀᴇᴘʟɪᴇs"),
            ("bizchats", "Vɪᴇᴡ ʀᴇᴄᴏʀᴅᴇᴅ ᴄᴜsᴛᴏᴍᴇʀ ᴄʜᴀᴛs"),
            ("biznote", "Sᴀᴠᴇ ᴀ ᴘʀɪᴠᴀᴛᴇ ᴄᴜsᴛᴏᴍᴇʀ ɴᴏᴛᴇ"),
            ("bizlabel", "Lᴀʙᴇʟ ᴀ ᴄᴜsᴛᴏᴍᴇʀ"),
            ("bizexclude", "Exᴄʟᴜᴅᴇ ᴀ ᴄᴜsᴛᴏᴍᴇʀ ꜰʀᴏᴍ ᴀᴜᴛᴏᴍᴀᴛɪᴏɴ"),
            ("bizinclude", "Rᴇsᴛᴏʀᴇ ᴀᴜᴛᴏᴍᴀᴛɪᴏɴ ꜰᴏʀ ᴀ ᴄᴜsᴛᴏᴍᴇʀ"),
            ("bizstats", "Vɪᴇᴡ Bᴜsɪɴᴇss Cᴇɴᴛᴇʀ ᴀɴᴀʟʏᴛɪᴄs"),
            ("bizsend", "Sᴇɴᴅ ᴀ ᴄᴜsᴛᴏᴍ ᴏʀ sᴀᴠᴇᴅ ʀᴇᴘʟʏ"),
        ]
        owner_commands = [
            ("auth", "Aᴜᴛʜᴏʀɪᴢᴇ ᴀ ᴜsᴇʀ ᴛᴏ ᴄᴏɴᴛʀᴏʟ ᴘʟᴀʏʙᴀᴄᴋ"),
            ("unauth", "Rᴇᴍᴏᴠᴇ ᴀ ᴘʟᴀʏʙᴀᴄᴋ-ᴀᴜᴛʜᴏʀɪᴢᴇᴅ ᴜsᴇʀ"),
            ("blacklist", "Bʟᴀᴄᴋʟɪsᴛ ᴀ ᴄʜᴀᴛ ᴏʀ ᴜsᴇʀ"),
            ("unblacklist", "Rᴇᴍᴏᴠᴇ ᴀ ᴄʜᴀᴛ ᴏʀ ᴜsᴇʀ ꜰʀᴏᴍ ʙʟᴀᴄᴋʟɪsᴛ"),
            ("sudoers", "Sʜᴏᴡ ᴛʜᴇ sᴜᴅᴏ ᴜsᴇʀ ʟɪsᴛ"),
            ("ac", "Sʜᴏᴡ ᴛʜᴇ ᴀᴄᴛɪᴠᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ᴄᴏᴜɴᴛ"),
            ("activevc", "Lɪsᴛ ᴀᴄᴛɪᴠᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛs"),
            ("broadcast", "Bʀᴏᴀᴅᴄᴀsᴛ ᴀ ʀᴇᴘʟɪᴇᴅ ᴍᴇssᴀɢᴇ"),
            ("eval", "Eᴠᴀʟᴜᴀᴛᴇ sᴀғᴇ ᴀʀɪᴛʜᴍᴇᴛɪᴄ ᴇxᴘʀᴇssɪᴏɴs — Oᴡɴᴇʀ ᴏɴʟʏ"),
            ("exec", "Mᴜʟᴛɪ-ʟɪɴᴇ sᴀɴᴅʙᴏx ᴇxᴇᴄᴜᴛɪᴏɴ (ᴅɪsᴀʙʟᴇᴅ ᴜɴᴛɪʟ sᴀɴᴅʙᴏx ɪs ᴄᴏɴғɪɢᴜʀᴇᴅ)"),
            ("logs", "Gᴇᴛ ᴛʜᴇ ʟᴀᴛᴇsᴛ ʙᴏᴛ ʟᴏɢ ꜰɪʟᴇ"),
            ("logger", "Eɴᴀʙʟᴇ ᴏʀ ᴅɪsᴀʙʟᴇ ʙᴏᴛ ʟᴏɢɢɪɴɢ"),
            ("restart", "Rᴇsᴛᴀʀᴛ ᴛʜᴇ ʙᴏᴛ"),
            ("addsudo", "Aᴅᴅ ᴀ sᴜᴅᴏ ᴜsᴇʀ"),
            ("rmsudo", "Rᴇᴍᴏᴠᴇ ᴀ sᴜᴅᴏ ᴜsᴇʀ"),
            ("getlink", "Fᴇᴛᴄʜ ᴄʜᴀᴛ ᴅᴇᴛᴀɪʟs ᴀɴᴅ ɪɴᴠɪᴛᴇ ʟɪɴᴋ — Oᴡɴᴇʀ ᴏɴʟʏ"),
        ]

        make_commands = lambda items: [
            pyrogram.types.BotCommand(command, description)
            for command, description in items
        ]

        try:
            await self.set_bot_commands(
                make_commands(public_commands + business_commands),
                scope=pyrogram.types.BotCommandScopeDefault(),
            )
            await self.set_bot_commands(
                make_commands(public_commands),
                scope=pyrogram.types.BotCommandScopeAllGroupChats(),
            )
            await self.set_bot_commands(
                make_commands(public_commands + business_commands[:5] + owner_commands),
                scope=pyrogram.types.BotCommandScopeChat(chat_id=self.owner),
            )
            logger.info("Telegram slash-command menus registered.")
        except Exception:
            logger.exception("Failed to register Telegram slash-command menus.")

    async def boot(self):
        """
        Starts the bot and performs initial setup.

        Raises:
            SystemExit: If the bot fails to access the log group or is not an administrator in the logger group.
        """
        try:
            await super().start()
        except Exception:
            logger.exception(
                "Telegram bot authorization failed. Check BOT_TOKEN, API_ID/API_HASH, "
                "and Telegram connectivity; do not rotate credentials until the "
                "underlying exception is identified."
            )
            raise
        if not getattr(self.me, "can_connect_to_business", False):
            logger.warning(
                "Telegram Business mode is not enabled for this bot in @BotFather. "
                "Enable Business Mode before connecting it from Chat Automation."
            )

        self.id = self.me.id
        self.name = self.me.first_name
        self.username = self.me.username
        self.mention = user_mention(self.me)

        await self._register_command_menu()

        try:
            await self.send_message(self.logger, "Bot Started")
            get = await self.get_chat_member(self.logger, self.id)
        except Exception as ex:
            raise SystemExit(f"Bot has failed to access the log group: {self.logger}\\nReason: {ex}")

        if get.status != pyrogram.enums.ChatMemberStatus.ADMINISTRATOR:
            raise SystemExit("Please promote the bot as an admin in logger group.")
        logger.info(f"Bot started as @{self.username}")

    async def exit(self):
        """
        Asynchronously stops the bot.
        """
        await super().stop()
        logger.info("Bot stopped.")
