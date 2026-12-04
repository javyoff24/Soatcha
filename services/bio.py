import asyncio, json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from hijridate import Gregorian, Hijri
from db import get_settings
from services.userbot import userbot

def next_target(item, today):
    kind=item.get("type","fixed")
    if kind=="fixed":
        target=date.fromisoformat(item["date"])
    elif kind=="birthday" or kind=="annual":
        month,day=int(item["month"]),int(item["day"])
        try: target=date(today.year,month,day)
        except ValueError: target=date(today.year,month,28)
        if target<today: target=date(today.year+1,month,day)
    elif kind=="newyear":
        target=date(today.year+1,1,1)
    elif kind=="ramadan":
        hijri=Gregorian(today.year,today.month,today.day).to_hijri()
        year=hijri.year
        target=Hijri(year,9,1).to_gregorian().datet
        if target<today:
            target=Hijri(year+1,9,1).to_gregorian().datet
    else:
        return None
    return target

async def bio_loop():
    while True:
        row=await get_settings()
        try:
            zone=ZoneInfo(row["timezone"])
            now=datetime.now(zone)
            tomorrow=(now+timedelta(days=1)).date()
            midnight=datetime.combine(tomorrow,datetime.min.time(),tzinfo=zone)
            wait=max(1,(midnight-now).total_seconds())
            if row["bio_enabled"]:
                today=now.date()
                entries=json.loads(row["bio_templates"] or "[]")
                texts=[]
                for item in entries:
                    target=next_target(item,today)
                    if target:
                        days=(target-today).days
                        if days>=0: texts.append(item["template"].replace("{days}",str(days)))
                if texts: await userbot.update_profile(about=" • ".join(texts)[:70])
            await asyncio.sleep(wait)
        except Exception:
            await asyncio.sleep(60)
