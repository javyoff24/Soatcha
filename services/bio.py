import asyncio, json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from hijridate import Gregorian, Hijri
from db import get_settings
from services.userbot import userbot

def next_target(item, today):
    kind = item.get("type", "fixed")
    if kind == "fixed":
        return date.fromisoformat(item["date"])
    if kind in ("birthday", "annual"):
        month, day = int(item["month"]), int(item["day"])
        year = today.year
        try:
            target = date(year, month, day)
        except ValueError:
            target = date(year, month, 28)
        if target < today:
            try:
                target = date(year + 1, month, day)
            except ValueError:
                target = date(year + 1, month, 28)
        return target
    if kind == "newyear":
        return date(today.year + 1, 1, 1)
    if kind == "ramadan":
        hijri = Gregorian(today.year, today.month, today.day).to_hijri()
        year = hijri.year
        target = Hijri(year, 9, 1).to_gregorian()
        if target < today:
            target = Hijri(year + 1, 9, 1).to_gregorian()
        return target
    return None

async def refresh_bio():
    row = await get_settings()
    if not row.get("bio_enabled"):
        return False
    today = datetime.now(ZoneInfo(row["timezone"])).date()
    entries = json.loads(row["bio_templates"] or "[]")
    texts = []
    for item in entries:
        target = next_target(item, today)
        if target:
            days = (target - today).days
            if days >= 0:
                texts.append(item["template"].replace("{days}", str(days)))
    if texts:
        return await userbot.update_profile(about=" • ".join(texts)[:70])
    return False

async def bio_loop():
    while True:
        try:
            row = await get_settings()
            zone = ZoneInfo(row["timezone"])
            now = datetime.now(zone)
            if row["bio_enabled"]:
                await refresh_bio()
            tomorrow = (now + timedelta(days=1)).date()
            midnight = datetime.combine(tomorrow, datetime.min.time(), tzinfo=zone)
            await asyncio.sleep(max(1, (midnight - now).total_seconds()))
        except Exception:
            await asyncio.sleep(60)
