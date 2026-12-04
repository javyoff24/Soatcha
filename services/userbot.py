import asyncio,logging
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError
from telethon.tl.functions.account import UpdateProfileRequest
from config import API_ID,API_HASH
from db import get_settings,decrypt_session
from fonts import format_digits
log=logging.getLogger(__name__)
class Userbot:
 def __init__(self): self.client=None
 async def connect(self):
  if self.client and self.client.is_connected(): return self.client
  row=await get_settings()
  raw=decrypt_session(row.get("session"))
  if not raw: return None
  self.client=TelegramClient(StringSession(raw),API_ID,API_HASH)
  await self.client.connect()
  if not await self.client.is_user_authorized():
   await self.client.disconnect(); self.client=None; return None
  return self.client
 async def update_profile(self,**kwargs):
  client=await self.connect()
  if not client: return False
  try:
   await client(UpdateProfileRequest(**kwargs)); return True
  except FloodWaitError as exc:
   await asyncio.sleep(exc.seconds+1)
   await client(UpdateProfileRequest(**kwargs)); return True
  except Exception:
   log.exception("Profilni yangilashda xatolik")
   return False
 async def update_clock(self,now_text):
  row=await get_settings()
  if not row["clock_enabled"]: return
  clock=format_digits(now_text,row["font_name"])
  first=row["first_name"] or ""
  suffix=" "+(row["separator"] or "|")+" "
  if suffix in first: first=first.split(suffix)[0]
  name=f"{first} {row['separator']} {clock}".strip()
  await self.update_profile(first_name=name,last_name=row["last_name"] or "")
 async def close(self):
  if self.client:
   await self.client.disconnect()
   self.client=None
userbot=Userbot()
