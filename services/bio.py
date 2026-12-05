import asyncio, json, logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from hijridate import Gregorian, Hijri
from db import get_settings, list_users
from services.userbot import userbot
from bio_fonts import apply_bio_font
log = logging.getLogger(__name__)

def next_target(item, today):
    kind=item.get("type","fixed")
    if kind=="fixed": return date.fromisoformat(item["date"])
    if kind in ("birthday","annual"):
        month,day=int(item["month"]),int(item["day"])
        try: target=date(today.year,month,day)
        except ValueError: target=date(today.year,month,28)
        if target<today:
            try: target=date(today.year+1,month,day)
            except ValueError: target=date(today.year+1,month,28)
        return target
    if kind=="newyear": return date(today.year+1,1,1)
    if kind=="ramadan":
        hijri=Gregorian(today.year,today.month,today.day).to_hijri()
        target=Hijri(hijri.year,9,1).to_gregorian()
        if target<today: target=Hijri(hijri.year+1,9,1).to_gregorian()
        return target
    return None

async def refresh_bio(user_id):
    row=await get_settings(user_id)
    if not row.get("bio_enabled"): return False
    today=datetime.now(ZoneInfo(row["timezone"])).date()
    entries=json.loads(row["bio_templates"] or "[]")
    texts=[]
    for item in entries:
        target=next_target(item,today)
        if target:
            days=(target-today).days
            if days>=0: texts.append(item["template"].replace("{days}",str(days)))
    if texts:
        combined = " • ".join(texts)[:70]
        styled = apply_bio_font(combined, row.get("bio_font") or "plain")
        return await userbot.update_profile(user_id,about=styled[:70])
    return False

async def bio_loop():
    # Run once per user's local calendar day, shortly after local midnight.
    last_run = {}
    while True:
        try:
            users = await list_users()
            for item in users:
                uid = item["user_id"]
                if not item["connected"] or not item["bio_enabled"]:
                    continue
                try:
                    row = await get_settings(uid)
                    today = datetime.now(ZoneInfo(row["timezone"])).date()
                    if last_run.get(uid) == today:
                        continue
                    if await refresh_bio(uid):
                        last_run[uid] = today
                except Exception:
                    log.exception("Bio refresh failed for user %s", uid)
        except Exception:
            log.exception("Bio scheduler failed")
        await asyncio.sleep(30)
