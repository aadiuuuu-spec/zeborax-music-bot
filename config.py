from os import getenv
from dotenv import load_dotenv

load_dotenv()

class Config:
    def __init__(self):
        self.API_ID = int(getenv("API_ID", 0))
        self.API_HASH = getenv("API_HASH")

        self.BOT_TOKEN = getenv("BOT_TOKEN")
        self.MONGO_URL = getenv("MONGO_URL")

        self.LOGGER_ID = int(getenv("LOGGER_ID", 0))
        self.STORAGE_CHANNEL = int(getenv("STORAGE_CHANNEL", "-1005973125484"))
        self.OWNER_ID = int(getenv("OWNER_ID", 0))

        self.DURATION_LIMIT = int(getenv("DURATION_LIMIT", 60)) * 60
        self.QUEUE_LIMIT = int(getenv("QUEUE_LIMIT", 20))
        self.PLAYLIST_LIMIT = int(getenv("PLAYLIST_LIMIT", 20))
        self.PLAYLIST_SONG_LIMIT = int(getenv("PLAYLIST_SONG_LIMIT", 50))

        self.SESSION1 = getenv("SESSION", getenv("SESSION_STRING", None))
        self.SESSION2 = getenv("SESSION2", None)
        self.SESSION3 = getenv("SESSION3", None)

        self.SUPPORT_CHAT = "https://t.me/Aadixbots"
        self.SUPPORT_CHANNEL = self.SUPPORT_CHAT
        self.BOT_NAME = "˹ᴢᴇᴠᴏʀᴧ ꭙ мᴜsɪᴄ˼ ♪"
        self.MUSIC_APP_URL = "https://zebora-music-site-aadi-d894.vercel.app"
        self.OWNER_USERNAME = "@Chocopie_paglu"

        self.AUTO_LEAVE: bool = getenv("AUTO_LEAVE", "False").lower() == "true"
        self.AUTO_END: bool = getenv("AUTO_END", "False").lower() == "true"
    
        self.THUMB_GEN: bool = getenv("THUMB_GEN", "True").lower() == "true"
        self.VIDEO_PLAY: bool = getenv("VIDEO_PLAY", "True").lower() == "true"

        self.LANG_CODE = getenv("LANG_CODE", "en")

        self.COOKIES_URL = [
            url for url in getenv("COOKIES_URL", "").split(" ")
            if url and "batbin.me" in url
        ]
        self.DEFAULT_THUMB = getenv("DEFAULT_THUMB", "https://te.legra.ph/file/3e40a408286d4eda24191.jpg")
        self.PING_IMG = getenv("PING_IMG", "https://raw.githubusercontent.com/aadiuuuu-spec/zeborax-music-bot/main/file_00000000ff688211bac356cc201cae2f.png")
        self.START_IMG = getenv("START_IMG", "https://raw.githubusercontent.com/aadiuuuu-spec/zeborax-music-bot/main/file_00000000ff688211bac356cc201cae2f.png")

    def check(self):
        # SESSION1 is the internal assistant name; its Railway variable is SESSION.
        required = {
            "API_ID": self.API_ID,
            "API_HASH": self.API_HASH,
            "BOT_TOKEN": self.BOT_TOKEN,
            "MONGO_URL": self.MONGO_URL,
            "LOGGER_ID": self.LOGGER_ID,
            "OWNER_ID": self.OWNER_ID,
            "SESSION or SESSION_STRING": self.SESSION1,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise SystemExit(
                f"Missing required environment variables: {', '.join(missing)}"
            )
