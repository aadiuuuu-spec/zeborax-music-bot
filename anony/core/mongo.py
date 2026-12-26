# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from random import randint
from time import time

from pymongo import AsyncMongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

from anony import config, logger, userbot


class MongoDB:
    def __init__(self):
        """
        Initialize the MongoDB connection.
        """
        self.mongo = AsyncMongoClient(config.MONGO_URL, serverSelectionTimeoutMS=12500)
        self.db = self.mongo.Anon

        self.admin_list = {}
        self.active_calls = {}
        self.admin_play = []
        self.blacklisted = []
        self.cmd_delete = []
        self.loop = {}
        self.autoplay = {}
        self.notified = []
        self.cache = self.db.cache
        self.logger = False

        self.assistant = {}
        self.assistantdb = self.db.assistant

        self.auth = {}
        self.authdb = self.db.auth

        self.chats = []
        self.chatsdb = self.db.chats

        self.lang = {}
        self.langdb = self.db.lang

        self.users = []
        self.usersdb = self.db.users

        self.favoritesdb = self.db.favorites
        self.playlistsdb = self.db.playlists

        self.businessdb = self.db.business

    async def connect(self) -> None:
        """Check if we can connect to the database.

        Raises:
            SystemExit: If the connection to the database fails.
        """
        try:
            start = time()
            await self.mongo.admin.command("ping")
            logger.info(f"Database connection successful. ({time() - start:.2f}s)")
            await self.load_cache()
        except Exception as e:
            raise SystemExit(f"Database connection failed: {type(e).__name__}") from e

    async def close(self) -> None:
        """Close the connection to the database."""
        await self.mongo.close()
        logger.info("Database connection closed.")

    # CACHE
    async def get_call(self, chat_id: int) -> bool:
        return chat_id in self.active_calls

    async def add_call(self, chat_id: int) -> None:
        self.active_calls[chat_id] = 1

    async def remove_call(self, chat_id: int) -> None:
        self.active_calls.pop(chat_id, None)

    async def playing(self, chat_id: int, paused: bool = None) -> bool | None:
        if paused is not None:
            self.active_calls[chat_id] = int(not paused)
        return bool(self.active_calls.get(chat_id, 0))

    async def get_admins(self, chat_id: int, reload: bool = False) -> list[int]:
        from anony.helpers._admins import reload_admins

        if chat_id not in self.admin_list or reload:
            self.admin_list[chat_id] = await reload_admins(chat_id)
        return self.admin_list[chat_id]

    async def get_loop(self, chat_id: int) -> int:
        return self.loop.get(chat_id, 0)

    async def set_loop(self, chat_id: int, count: int) -> None:
        self.loop[chat_id] = count

    async def get_autoplay(self, chat_id: int) -> bool:
        if chat_id not in self.autoplay:
            doc = await self.chatsdb.find_one({"_id": chat_id})
            self.autoplay[chat_id] = bool(doc.get("autoplay", False)) if doc else False
        return self.autoplay[chat_id]

    async def set_autoplay(self, chat_id: int, enabled: bool) -> None:
        await self.chatsdb.update_one(
            {"_id": chat_id}, {"$set": {"autoplay": bool(enabled)}}, upsert=True
        )
        self.autoplay[chat_id] = bool(enabled)

    # AUTH METHODS
    async def _get_auth(self, chat_id: int) -> set[int]:
        if chat_id not in self.auth:
            doc = await self.authdb.find_one({"_id": chat_id}) or {}
            self.auth[chat_id] = set(doc.get("user_ids", []))
        return self.auth[chat_id]

    async def is_auth(self, chat_id: int, user_id: int) -> bool:
        return user_id in await self._get_auth(chat_id)

    async def add_auth(self, chat_id: int, user_id: int) -> None:
        users = await self._get_auth(chat_id)
        if user_id in users:
            return
        await self.authdb.update_one(
            {"_id": chat_id}, {"$addToSet": {"user_ids": user_id}}, upsert=True
        )
        users.add(user_id)

    async def rm_auth(self, chat_id: int, user_id: int) -> None:
        users = await self._get_auth(chat_id)
        if user_id not in users:
            return
        await self.authdb.update_one(
            {"_id": chat_id}, {"$pull": {"user_ids": user_id}}
        )
        users.discard(user_id)

    # ASSISTANT METHODS
    async def set_assistant(self, chat_id: int) -> int:
        num = randint(1, len(userbot.clients))
        await self.assistantdb.update_one(
            {"_id": chat_id},
            {"$set": {"num": num}},
            upsert=True,
        )
        self.assistant[chat_id] = num
        return num

    async def get_assistant(self, chat_id: int):
        from anony import anon

        if chat_id not in self.assistant:
            doc = await self.assistantdb.find_one({"_id": chat_id})
            num = doc["num"] if doc else None

            if not num or num > len(anon.clients):
                num = await self.set_assistant(chat_id)
            self.assistant[chat_id] = num

        return anon.clients[self.assistant[chat_id] - 1]

    async def get_client(self, chat_id: int):
        if chat_id not in self.assistant:
            await self.get_assistant(chat_id)

        num = self.assistant[chat_id]
        if num > len(userbot.clients):
            num = await self.set_assistant(chat_id)
            self.assistant[chat_id] = num

        # Keep the database's assistant index aligned with the ordered list of
        # successfully started Pyrogram/Kurigram clients. Fixed slot lookup breaks
        # when SESSION1 or SESSION2 is absent.
        return userbot.clients[num - 1] if 0 < num <= len(userbot.clients) else None

    # BLACKLIST METHODS
    async def add_blacklist(self, chat_id: int) -> None:
        if str(chat_id).startswith("-"):
            await self.cache.update_one(
                {"_id": "bl_chats"},
                {"$addToSet": {"chat_ids": chat_id}},
                upsert=True,
            )
            if chat_id not in self.blacklisted:
                self.blacklisted.append(chat_id)
            return
        await self.cache.update_one(
            {"_id": "bl_users"},
            {"$addToSet": {"user_ids": chat_id}},
            upsert=True,
        )

    async def del_blacklist(self, chat_id: int) -> None:
        if str(chat_id).startswith("-"):
            await self.cache.update_one(
                {"_id": "bl_chats"},
                {"$pull": {"chat_ids": chat_id}},
            )
            if chat_id in self.blacklisted:
                self.blacklisted.remove(chat_id)
            return
        await self.cache.update_one(
            {"_id": "bl_users"},
            {"$pull": {"user_ids": chat_id}},
        )

    async def get_blacklisted(self, chat: bool = False) -> list[int]:
        if chat:
            if not self.blacklisted:
                doc = await self.cache.find_one({"_id": "bl_chats"})
                self.blacklisted.extend(doc.get("chat_ids", []) if doc else [])
            return self.blacklisted
        doc = await self.cache.find_one({"_id": "bl_users"})
        return doc.get("user_ids", []) if doc else []

    # CHAT METHODS
    async def is_chat(self, chat_id: int) -> bool:
        return chat_id in self.chats

    async def add_chat(self, chat_id: int) -> None:
        await self.chatsdb.update_one(
            {"_id": chat_id}, {"$setOnInsert": {"_id": chat_id}}, upsert=True
        )
        if chat_id not in self.chats:
            self.chats.append(chat_id)

    async def rm_chat(self, chat_id: int) -> None:
        await self.chatsdb.delete_one({"_id": chat_id})
        if chat_id in self.chats:
            self.chats.remove(chat_id)

    async def get_chats(self) -> list:
        if not self.chats:
            self.chats.extend([chat["_id"] async for chat in self.chatsdb.find()])
        return self.chats

    # COMMAND DELETE
    async def get_cmd_delete(self, chat_id: int) -> bool:
        if chat_id not in self.cmd_delete:
            doc = await self.chatsdb.find_one({"_id": chat_id})
            if doc and doc.get("cmd_delete"):
                self.cmd_delete.append(chat_id)
        return chat_id in self.cmd_delete

    async def set_cmd_delete(self, chat_id: int, delete: bool = False) -> None:
        await self.chatsdb.update_one(
            {"_id": chat_id},
            {"$set": {"cmd_delete": bool(delete)}},
            upsert=True,
        )
        if delete and chat_id not in self.cmd_delete:
            self.cmd_delete.append(chat_id)
        elif not delete and chat_id in self.cmd_delete:
            self.cmd_delete.remove(chat_id)

    # LANGUAGE METHODS
    async def set_lang(self, chat_id: int, lang_code: str):
        await self.langdb.update_one(
            {"_id": chat_id},
            {"$set": {"lang": lang_code}},
            upsert=True,
        )
        self.lang[chat_id] = lang_code

    async def get_lang(self, chat_id: int) -> str:
        if chat_id not in self.lang:
            doc = await self.langdb.find_one({"_id": chat_id})
            self.lang[chat_id] = doc["lang"] if doc else config.LANG_CODE
        return self.lang[chat_id]

    # LOGGER METHODS
    async def is_logger(self) -> bool:
        return self.logger

    async def get_logger(self) -> bool:
        doc = await self.cache.find_one({"_id": "logger"})
        if doc:
            self.logger = doc["status"]
        return self.logger

    async def set_logger(self, status: bool) -> None:
        self.logger = status
        await self.cache.update_one(
            {"_id": "logger"},
            {"$set": {"status": status}},
            upsert=True,
        )

    # PLAY MODE METHODS
    async def get_play_mode(self, chat_id: int) -> bool:
        if chat_id not in self.admin_play:
            doc = await self.chatsdb.find_one({"_id": chat_id})
            if doc and doc.get("admin_play"):
                self.admin_play.append(chat_id)
        return chat_id in self.admin_play

    async def set_play_mode(self, chat_id: int, remove: bool = False) -> None:
        await self.chatsdb.update_one(
            {"_id": chat_id},
            {"$set": {"admin_play": not remove}},
            upsert=True,
        )
        if remove and chat_id in self.admin_play:
            self.admin_play.remove(chat_id)
        elif not remove and chat_id not in self.admin_play:
            self.admin_play.append(chat_id)

    # SUDO METHODS
    async def add_sudo(self, user_id: int) -> None:
        await self.cache.update_one(
            {"_id": "sudoers"}, {"$addToSet": {"user_ids": user_id}}, upsert=True
        )

    async def del_sudo(self, user_id: int) -> None:
        await self.cache.update_one(
            {"_id": "sudoers"}, {"$pull": {"user_ids": user_id}}
        )

    async def get_sudoers(self) -> list[int]:
        doc = await self.cache.find_one({"_id": "sudoers"})
        return doc.get("user_ids", []) if doc else []

    # PERSONAL MUSIC FAVORITES
    async def add_favorite(self, user_id: int, media) -> bool:
        """Save a track to a user's personal library without duplicates."""
        track = {
            "id": str(media.id),
            "title": str(media.title or "Unknown"),
            "url": str(media.url or ""),
            "duration": str(media.duration or "00:00"),
            "thumbnail": str(getattr(media, "thumbnail", None) or ""),
            "video": bool(getattr(media, "video", False)),
            "saved_at": int(time()),
        }
        # Ensure the parent document exists, then use a conditional atomic
        # update so simultaneous saves cannot create duplicate track IDs.
        await self.favoritesdb.update_one(
            {"_id": user_id},
            {"$setOnInsert": {"tracks": []}},
            upsert=True,
        )
        result = await self.favoritesdb.update_one(
            {"_id": user_id, "tracks.id": {"$ne": track["id"]}},
            {"$push": {"tracks": track}},
        )
        return bool(result.modified_count)

    async def get_favorites(self, user_id: int) -> list[dict]:
        """Return a user's saved tracks, newest first."""
        doc = await self.favoritesdb.find_one({"_id": user_id}) or {}
        return list(reversed(doc.get("tracks", [])))

    async def get_favorite(self, user_id: int, track_id: str) -> dict | None:
        """Find one saved track belonging to the requesting user."""
        doc = await self.favoritesdb.find_one(
            {"_id": user_id, "tracks.id": str(track_id)},
            {"tracks.$": 1},
        )
        tracks = doc.get("tracks", []) if doc else []
        return tracks[0] if tracks else None

    async def remove_favorite(self, user_id: int, track_id: str) -> bool:
        result = await self.favoritesdb.update_one(
            {"_id": user_id},
            {"$pull": {"tracks": {"id": str(track_id)}}},
        )
        return bool(result.modified_count)


    # PERSONAL PLAYLISTS
    async def _save_playlists_if_unchanged(
        self, user_id: int, original: list | None, updated: list
    ) -> bool:
        """Compare-and-swap playlist writes to avoid lost concurrent updates."""
        if original is None:
            try:
                result = await self.playlistsdb.update_one(
                    {"_id": user_id, "playlists": {"$exists": False}},
                    {"$set": {"playlists": updated}},
                    upsert=True,
                )
            except DuplicateKeyError:
                return False
        else:
            result = await self.playlistsdb.update_one(
                {"_id": user_id, "playlists": original},
                {"$set": {"playlists": updated}},
            )
        return bool(result.modified_count)

    async def create_playlist(self, user_id: int, name: str, limit: int) -> str:
        for _ in range(5):
            doc = await self.playlistsdb.find_one({"_id": user_id})
            original = list(doc.get("playlists", [])) if doc and "playlists" in doc else None
            playlists = list(original or [])
            if any(str(item.get("name", "")).casefold() == name.casefold() for item in playlists):
                return "exists"
            if len(playlists) >= max(int(limit), 1):
                return "limit"
            playlists.append({"name": name, "tracks": []})
            if await self._save_playlists_if_unchanged(user_id, original, playlists):
                return "created"
        return "conflict"

    async def get_playlists(self, user_id: int) -> list[dict]:
        doc = await self.playlistsdb.find_one({"_id": user_id}) or {}
        return list(doc.get("playlists", []))

    async def get_playlist(self, user_id: int, name: str) -> dict | None:
        playlists = await self.get_playlists(user_id)
        return next((item for item in playlists if str(item.get("name", "")).casefold() == name.casefold()), None)

    async def add_playlist_track(self, user_id: int, name: str, track: dict, limit: int) -> str:
        track_id = str(track.get("id") or "")
        if not track_id:
            return "missing"
        for _ in range(5):
            doc = await self.playlistsdb.find_one({"_id": user_id})
            original = list(doc.get("playlists", [])) if doc and "playlists" in doc else None
            playlists = list(original or [])
            target = next((item for item in playlists if str(item.get("name", "")).casefold() == name.casefold()), None)
            if target is None:
                return "missing"
            tracks = list(target.get("tracks", []))
            if any(str(item.get("id", "")) == track_id for item in tracks):
                return "duplicate"
            if len(tracks) >= max(int(limit), 1):
                return "full"
            tracks.append(dict(track))
            target["tracks"] = tracks
            if await self._save_playlists_if_unchanged(user_id, original, playlists):
                return "added"
        return "conflict"

    async def remove_playlist_track(self, user_id: int, name: str, index: int) -> dict | None:
        for _ in range(5):
            doc = await self.playlistsdb.find_one({"_id": user_id})
            if not doc:
                return None
            original = list(doc.get("playlists", []))
            playlists = list(original)
            target = next((item for item in playlists if str(item.get("name", "")).casefold() == name.casefold()), None)
            if target is None:
                return None
            tracks = list(target.get("tracks", []))
            if index < 0 or index >= len(tracks):
                return None
            removed = tracks.pop(index)
            target["tracks"] = tracks
            if await self._save_playlists_if_unchanged(user_id, original, playlists):
                return removed
        return None

    async def delete_playlist(self, user_id: int, name: str) -> bool:
        for _ in range(5):
            doc = await self.playlistsdb.find_one({"_id": user_id})
            if not doc:
                return False
            original = list(doc.get("playlists", []))
            updated = [
                item for item in original
                if str(item.get("name", "")).casefold() != name.casefold()
            ]
            if len(updated) == len(original):
                return False
            if await self._save_playlists_if_unchanged(user_id, original, updated):
                return True
        return False

    # GROUP NOTES
    async def save_note(self, chat_id: int, name: str, content: str) -> None:
        await self.db.notes.update_one(
            {"_id": chat_id},
            {"$set": {f"items.{name.lower()}": content}},
            upsert=True,
        )

    async def get_note(self, chat_id: int, name: str) -> str | None:
        doc = await self.db.notes.find_one({"_id": chat_id}) or {}
        return (doc.get("items") or {}).get(name.lower())

    async def list_notes(self, chat_id: int) -> list[str]:
        doc = await self.db.notes.find_one({"_id": chat_id}) or {}
        return sorted((doc.get("items") or {}).keys())

    async def delete_note(self, chat_id: int, name: str) -> bool:
        result = await self.db.notes.update_one(
            {"_id": chat_id},
            {"$unset": {f"items.{name.lower()}": ""}},
        )
        return bool(result.modified_count)

    # GROUP WELCOME SETTINGS
    async def get_welcome_enabled(self, chat_id: int) -> bool:
        doc = await self.chatsdb.find_one({"_id": chat_id}) or {}
        return bool(doc.get("welcome_enabled", True))

    async def set_welcome_enabled(self, chat_id: int, enabled: bool) -> None:
        await self.chatsdb.update_one(
            {"_id": chat_id},
            {"$set": {"welcome_enabled": bool(enabled)}},
            upsert=True,
        )

    # USER METHODS
    async def is_user(self, user_id: int) -> bool:
        return user_id in self.users

    async def add_user(self, user_id: int) -> None:
        # A cache check followed by insert_one is not atomic: repeated or
        # concurrent /start updates can race and raise DuplicateKeyError.
        # Upsert with $setOnInsert makes registration idempotent.
        await self.usersdb.update_one(
            {"_id": user_id},
            {"$setOnInsert": {"_id": user_id}},
            upsert=True,
        )
        if user_id not in self.users:
            self.users.append(user_id)

    async def rm_user(self, user_id: int) -> None:
        await self.usersdb.delete_one({"_id": user_id})
        if user_id in self.users:
            self.users.remove(user_id)

    async def get_users(self) -> list:
        if not self.users:
            self.users.extend([user["_id"] async for user in self.usersdb.find()])
        return self.users



    # TELEGRAM BUSINESS AUTOREPLY
    async def get_business_autoreply(self, user_id: int) -> dict:
        """Return per-account Telegram Business auto-reply settings."""
        doc = await self.businessdb.find_one({"_id": user_id}) or {}
        return {
            "enabled": bool(doc.get("autoreply_enabled", False)),
            "text": str(
                doc.get(
                    "autoreply_text",
                    "Thanks for your message! I'll get back to you as soon as possible.",
                )
            ),
        }

    async def set_business_autoreply(
        self,
        user_id: int,
        *,
        enabled: bool | None = None,
        text: str | None = None,
    ) -> None:
        """Update only the supplied business auto-reply settings."""
        fields = {}
        if enabled is not None:
            fields["autoreply_enabled"] = bool(enabled)
        if text is not None:
            fields["autoreply_text"] = str(text)
        if fields:
            await self.businessdb.update_one(
                {"_id": user_id}, {"$set": fields}, upsert=True
            )

    async def business_reply_allowed(
        self, user_id: int, chat_id: int, cooldown: int = 21600
    ) -> bool:
        """Limit automatic replies to one per managed chat every six hours."""
        now = time()
        key = f"last_replies.{chat_id}"
        # Atomic reservation prevents simultaneous incoming messages from
        # triggering duplicate replies for the same managed chat.
        reserved = await self.businessdb.find_one_and_update(
            {
                "_id": user_id,
                "$or": [
                    {key: {"$lte": now - cooldown}},
                    {key: {"$exists": False}},
                ],
            },
            {"$set": {key: now}},
        )
        return reserved is not None

    # BUSINESS CENTER DATA
    async def get_business_data(self, user_id: int) -> dict:
        return await self.businessdb.find_one({"_id": user_id}) or {"_id": user_id}

    async def update_business_data(self, user_id: int, fields: dict) -> None:
        if fields:
            await self.businessdb.update_one({"_id": user_id}, {"$set": fields}, upsert=True)

    async def add_business_rule(self, user_id: int, keyword: str, reply: str) -> int:
        # Seed the counter from legacy rules, then increment atomically.
        existing = await self.get_business_data(user_id)
        highest = max(
            [int(item.get("id", 0)) for item in existing.get("rules", [])] + [0]
        )
        try:
            await self.businessdb.update_one(
                {"_id": user_id},
                {"$max": {"next_rule_id": highest}},
                upsert=True,
            )
        except DuplicateKeyError:
            # Another first-time writer created the document concurrently.
            await self.businessdb.update_one(
                {"_id": user_id}, {"$max": {"next_rule_id": highest}}
            )
        counter = await self.businessdb.find_one_and_update(
            {"_id": user_id},
            {"$inc": {"next_rule_id": 1}},
            return_document=ReturnDocument.AFTER,
        )
        rule_id = int(counter.get("next_rule_id", highest + 1))
        await self.businessdb.update_one(
            {"_id": user_id},
            {"$push": {"rules": {
                "id": rule_id,
                "keyword": keyword.casefold(),
                "reply": reply,
            }}},
        )
        return rule_id

    async def remove_business_rule(self, user_id: int, rule_id: int) -> bool:
        result = await self.businessdb.update_one(
            {"_id": user_id, "rules.id": rule_id},
            {"$pull": {"rules": {"id": rule_id}}},
        )
        return bool(result.modified_count)

    async def increment_business_metrics(self, user_id: int, **increments) -> None:
        allowed = {"incoming_count", "reply_count", "rule_match_count"}
        fields = {
            key: int(value)
            for key, value in increments.items()
            if key in allowed and int(value) != 0
        }
        if fields:
            await self.businessdb.update_one(
                {"_id": user_id}, {"$inc": fields}, upsert=True
            )

    async def business_chat_allowed(self, user_id: int, chat_id: int) -> bool:
        doc = await self.get_business_data(user_id)
        return chat_id not in doc.get("excluded_chats", [])

    async def business_mark_reply(self, user_id: int, chat_id: int) -> bool:
        now = time()
        key = f"last_replies.{chat_id}"
        reserved = await self.businessdb.find_one_and_update(
            {"_id": user_id, "$or": [{key: {"$lte": now - 21600}}, {key: {"$exists": False}}]},
            {"$set": {key: now}},
        )
        return reserved is not None

    async def migrate_coll(self) -> None:
        logger.info("Migrating users and chats from old collections...")

        users, musers, mchats = [], [], []
        seen_chats, seen_users = set(), set()
        users.extend([user async for user in self.usersdb.find()])
        users.extend([user async for user in self.db.tgusersdb.find()])

        for user in users:
            _id = user.get("_id")
            if isinstance(_id, int):
                user_id = _id
            else:
                user_id = int(user.get("user_id"))

            if user_id in seen_users:
                continue
            seen_users.add(user_id)
            musers.append({"_id": user_id})

        await self.usersdb.drop()
        await self.db.tgusersdb.drop()
        if musers:
            await self.usersdb.insert_many(musers)

        async for chat in self.chatsdb.find():
            _id = chat.get("_id")
            if isinstance(_id, int):
                chat_id = _id
            else:
                chat_id = int(chat.get("chat_id"))

            if chat_id in seen_chats:
                continue
            seen_chats.add(chat_id)
            mchats.append({"_id": chat_id})

        await self.chatsdb.drop()
        if mchats:
            await self.chatsdb.insert_many(mchats)

        await self.cache.insert_one({"_id": "migrated"})
        logger.info("Migration completed successfully.")

    async def load_cache(self) -> None:
        doc = await self.cache.find_one({"_id": "migrated"})
        if not doc:
            await self.migrate_coll()

        await self.get_chats()
        await self.get_users()
        await self.get_blacklisted(True)
        await self.get_logger()
        logger.info("Database cache loaded.")
