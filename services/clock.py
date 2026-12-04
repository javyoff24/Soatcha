import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
from services.userbot import userbot
from db import get_settings
async def clock_loop():
 while True:
  now=datetime.now()
  await asyncio.sleep(max(0,60-now.second-now.microsecond/1_000_000))
  row=await get_settings()
  if row["clock_enabled"]:
   try: await userbot.update_clock(datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M"))
   except Exception: pass
