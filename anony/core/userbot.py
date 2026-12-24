# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import Client

from anony import config, logger
from anony.user_text import user_mention


class Userbot(Client):
    def __init__(self):
        """Initialize the configured assistant clients."""
        self.clients = []
        clients = {"one": "SESSION1", "two": "SESSION2", "three": "SESSION3"}
        for key, string_key in clients.items():
            name = f"AnonyUB{key[-1]}"
            session = getattr(config, string_key)
            setattr(
                self,
                key,
                Client(
                    name=name,
                    api_id=config.API_ID,
                    api_hash=config.API_HASH,
                    session_string=session,
                ),
            )

    async def boot_client(self, num: int, ub: Client):
        """Start one assistant and verify access to the logger chat."""
        clients = {1: self.one, 2: self.two, 3: self.three}
        client = clients[num]
        await client.start()
        try:
            me = await client.get_me()
            await client.send_message(config.LOGGER_ID, "Assistant Started")
        except Exception as error:
            try:
                await client.stop()
            except Exception:
                logger.exception("Failed to stop assistant %s after startup failure.", num)
            raise SystemExit(
                f"Assistant {num} failed its logger-chat startup check: "
                f"{type(error).__name__}"
            ) from error

        client.id = me.id
        client.name = me.first_name
        client.username = me.username
        client.mention = user_mention(me)
        if client not in self.clients:
            self.clients.append(client)
        try:
            await client.join_chat("fallenx")
        except Exception:
            pass
        logger.info("Assistant %s started as @%s", num, client.username)

    async def boot(self):
        """Start configured assistants, rolling back partial startup on failure."""
        try:
            if config.SESSION1:
                await self.boot_client(1, self.one)
            if config.SESSION2:
                await self.boot_client(2, self.two)
            if config.SESSION3:
                await self.boot_client(3, self.three)
        except BaseException:
            await self.exit()
            raise

    async def exit(self):
        """Stop only assistants that successfully started."""
        clients, self.clients = self.clients, []
        for client in reversed(clients):
            try:
                await client.stop()
            except Exception:
                logger.exception(
                    "Failed to stop assistant client %s during shutdown.",
                    getattr(client, "name", "unknown"),
                )
        logger.info("Assistants stopped.")
