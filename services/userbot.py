import asyncio, logging
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError
from telethon.tl.functions.account import UpdateProfileRequest
from config import API_ID, API_HASH
from db import get_settings, decrypt_session, clear_session, set_value
from fonts import format_digits
log = logging.getLogger(__name__)

class UserbotManager:
    def __init__(self):
        self.clients = {}
        self.locks = {}
        self.profile_locks = {}
        self.retry_after = {}
        self.failures = {}
        self.profile_retry_after = {}

    async def connect(self, user_id):
        now = asyncio.get_running_loop().time()
        if now < self.retry_after.get(user_id, 0):
            return None
        lock = self.locks.setdefault(user_id, asyncio.Lock())
        async with lock:
            client = self.clients.get(user_id)
            if client and client.is_connected():
                return client
            if client:
                self.clients.pop(user_id, None)

            row = await get_settings(user_id)
            raw = decrypt_session(row.get("session"))
            if not raw:
                log.warning("No saved Telegram session for user_id=%s", user_id)
                return None

            client = TelegramClient(StringSession(raw), API_ID, API_HASH)
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    await client.disconnect()
                    # A revoked/expired session must not be retried every scheduler
                    # tick. Mark the account disconnected and pause automation; the
                    # owner can reconnect from the Mini App at any time.
                    await clear_session(user_id)
                    for setting in ("clock_enabled", "bio_enabled", "auto_reply_enabled"):
                        await set_value(setting, False, user_id)
                    self.retry_after.pop(user_id, None)
                    self.failures.pop(user_id, None)
                    log.warning("Telegram session expired; automation paused and reconnect required for user_id=%s", user_id)
                    return None

                from services.autoreply import attach_auto_reply
                await attach_auto_reply(client, user_id)
                self.clients[user_id] = client
                self.retry_after.pop(user_id, None)
                self.failures.pop(user_id, None)
                return client
            except Exception:
                try:
                    if client.is_connected():
                        await client.disconnect()
                except Exception:
                    log.exception("Failed to close an incomplete Telegram connection for user_id=%s", user_id)
                failures = self.failures.get(user_id, 0) + 1
                self.failures[user_id] = failures
                delay = min(30 * (2 ** min(failures - 1, 5)), 900)
                self.retry_after[user_id] = asyncio.get_running_loop().time() + delay
                log.exception("Telegram session connection failed for user_id=%s; retry in %ss", user_id, delay)
                raise

    async def update_profile(self, user_id, **kwargs):
        now = asyncio.get_running_loop().time()
        if now < self.profile_retry_after.get(user_id, 0):
            return False
        lock = self.profile_locks.setdefault(user_id, asyncio.Lock())
        async with lock:
            client = await self.connect(user_id)
            if not client:
                return False
            try:
                await client(UpdateProfileRequest(**kwargs))
                self.profile_retry_after.pop(user_id, None)
                return True
            except FloodWaitError as exc:
                # Never block the global minute scheduler while waiting out a
                # long Telegram flood limit. The next scheduled pass can retry.
                delay = max(5, int(exc.seconds))
                self.profile_retry_after[user_id] = asyncio.get_running_loop().time() + delay
                log.warning(
                    "Telegram profile update rate-limited for user_id=%s wait_seconds=%s",
                    user_id, delay,
                )
                return False
            except Exception:
                self.profile_retry_after[user_id] = asyncio.get_running_loop().time() + 30
                log.exception("Profile update failed for user %s; retry in 30s", user_id)
                return False

    async def update_clock(self, user_id, now_text):
        row = await get_settings(user_id)
        if not row["clock_enabled"]:
            return False
        clock = format_digits(now_text, row["font_name"])
        first = row["first_name"] or ""
        suffix = " " + (row["separator"] or "|") + " "
        if suffix in first:
            first = first.split(suffix)[0]
        name = f"{first} {row['separator']} {clock}".strip()
        return await self.update_profile(
            user_id, first_name=name, last_name=row["last_name"] or ""
        )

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
            self.profile_retry_after.pop(uid, None)
            if client:
                pending = getattr(client, "_soatcha_auto_reply_pending", {})
                tasks = [
                    item.get("task")
                    for item in pending.values()
                    if item.get("task") and not item["task"].done()
                ]
                for task in tasks:
                    task.cancel()
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                pending.clear()
                try:
                    await client.disconnect()
                except Exception:
                    log.exception("Failed to disconnect Telegram client for user_id=%s", uid)

userbot = UserbotManager()
