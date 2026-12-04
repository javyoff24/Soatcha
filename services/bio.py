import asyncio,json
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from db import get_settings
from services.userbot import userbot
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
     days=(date.fromisoformat(item["date"])-today).days
     if days>=0: texts.append(item["template"].replace("{days}",str(days)))
    if texts: await userbot.update_profile(about=" • ".join(texts)[:70])
   await asyncio.sleep(wait)
  except Exception:
   await asyncio.sleep(60)
