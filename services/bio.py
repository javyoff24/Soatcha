import asyncio,json
from datetime import date,datetime
from zoneinfo import ZoneInfo
from db import get_settings
from services.userbot import userbot
async def bio_loop():
 while True:
  row=await get_settings()
  if row["bio_enabled"]:
   try:
    today=datetime.now(ZoneInfo(row["timezone"])).date()
    entries=json.loads(row["bio_templates"] or "[]")
    texts=[]
    for item in entries:
     days=(date.fromisoformat(item["date"])-today).days
     if days>=0: texts.append(item["template"].replace("{days}",str(days)))
    if texts: await userbot.update_profile(about=" • ".join(texts)[:70])
   except Exception: pass
  await asyncio.sleep(3600)
