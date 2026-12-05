import asyncio, logging
from datetime import datetime
from zoneinfo import ZoneInfo
from db import list_users, get_settings
from services.userbot import userbot
log=logging.getLogger(__name__)

async def clock_loop():
    while True:
        now_utc=datetime.now()
        await asyncio.sleep(max(1,60-now_utc.second-now_utc.microsecond/1_000_000))
        try:
            for item in await list_users():
                uid=item["user_id"]
                if not item["connected"] or not item["clock_enabled"]:
                    continue
                try:
                    row=await get_settings(uid)
                    now=datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M")
                    ok=await userbot.update_clock(uid,now)
                    if not ok:
                        log.warning("Clock update not completed for user_id=%s",uid)
                    else:
                        log.info("Clock updated for user_id=%s at %s",uid,now)
                except Exception:
                    log.exception("Minute clock update failed for user_id=%s",uid)
        except Exception:
            log.exception("Clock scheduler failed")
