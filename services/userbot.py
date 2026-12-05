import asyncio, logging
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError
from telethon.tl.functions.account import UpdateProfileRequest
from config import API_ID, API_HASH
from db import get_settings, decrypt_session
from fonts import format_digits
log = logging.getLogger(__name__)

class UserbotManager:
    def __init__(self):
        self.clients = {}
        self.locks = {}
    async def connect(self, user_id):
        lock = self.locks.setdefault(user_id, asyncio.Lock())
        async with lock:
            client = self.clients.get(user_id)
            if client and client.is_connected():
                return client
            row = await get_settings(user_id)
            raw = decrypt_session(row.get("session"))
            if not raw:
                return None
            client = TelegramClient(StringSession(raw), API_ID, API_HASH)
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                return None
            self.clients[user_id] = client
            from services.autoreply import attach_auto_reply
            await attach_auto_reply(client, user_id)
            return client
    async def update_profile(self, user_id, **kwargs):
        client = await self.connect(user_id)
        if not client: return False
        try:
            await client(UpdateProfileRequest(**kwargs)); return True
        except FloodWaitError as exc:
            await asyncio.sleep(exc.seconds + 1)
            await client(UpdateProfileRequest(**kwargs)); return True
        except Exception:
            log.exception("Profile update failed for user %s", user_id)
            return False
    async def update_clock(self, user_id, now_text):
        row = await get_settings(user_id)
        if not row["clock_enabled"]: return False
        clock = format_digits(now_text, row["font_name"])
        first = row["first_name"] or ""
        suffix = " " + (row["separator"] or "|") + " "
        if suffix in first: first = first.split(suffix)[0]
        name = f"{first} {row['separator']} {clock}".strip()
        return await self.update_profile(user_id, first_name=name, last_name=row["last_name"] or "")
    async def restore_all(self):
        from db import list_users
        for item in await list_users():
            if item.get("connected"):
                try:
                    await self.connect(item["user_id"])
                except Exception:
                    log.exception("Could not restore userbot listener for user %s", item["user_id"])
    async def close(self, user_id=None):
        ids = [user_id] if user_id is not None else list(self.clients)
        for uid in ids:
            client = self.clients.pop(uid, None)
            if client:
                await client.disconnect()

userbot = UserbotManager()
