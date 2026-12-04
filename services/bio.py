import json
from datetime import date,datetime
from zoneinfo import ZoneInfo
from aiosqlite import connect
from config import DB_PATH
from db import get_user
from services.userbot import manager
async def refresh_bios():
 async with connect(DB_PATH) as db:
  cur=await db.execute('SELECT user_id,timezone FROM users WHERE bio_enabled=1'); rows=await cur.fetchall()
 for uid,tz in rows:
  try:
   user=await get_user(uid); today=datetime.now(ZoneInfo(tz)).date(); templates=json.loads(user['bio_templates'] or '[]'); parts=[]
   for item in templates:
    days=(date.fromisoformat(item['date'])-today).days
    if days>=0: parts.append(item['template'].replace('{days}',str(days)))
   if parts: await manager.update_bio(uid,' • '.join(parts))
  except Exception: continue
