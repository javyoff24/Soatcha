import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
from aiosqlite import connect
from config import DB_PATH
from services.userbot import manager
async def clock_loop():
 while True:
  now=datetime.now(); await asyncio.sleep(max(0,60-now.second-now.microsecond/1000000))
  async with connect(DB_PATH) as db:
   cur=await db.execute('SELECT user_id,timezone FROM users WHERE clock_enabled=1'); rows=await cur.fetchall()
  for uid,tz in rows:
   try: await manager.update_clock(uid,datetime.now(ZoneInfo(tz)).strftime('%H:%M'))
   except Exception: continue
