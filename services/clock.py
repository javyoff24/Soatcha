import asyncio, logging
from datetime import datetime
from zoneinfo import ZoneInfo
from db import list_users, get_settings
from services.userbot import userbot
log = logging.getLogger(__name__)

async def clock_loop():
    while True:
        try:
            users = await list_users()
            for item in users:
                uid = item["user_id"]
                if not item["connected"] or not item["clock_enabled"]:
                    continue
                try:
                    row = await get_settings(uid)
                    now = datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M")
                    await userbot.update_clock(uid, now)
                except Exception:
                    log.exception("Minute clock update failed for user %s", uid)
        except Exception:
            log.exception("Clock scheduler failed")
        await asyncio.sleep(60)
