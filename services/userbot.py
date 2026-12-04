import asyncio,logging
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError,SessionPasswordNeededError
from telethon.tl.functions.account import UpdateProfileRequest
from config import API_ID,API_HASH
from db import get_user,save_session,set_value,decrypt_session
from fonts import format_digits
log=logging.getLogger(__name__)
class UserbotManager:
 def __init__(self): self.clients={}; self.pending={}
 async def begin_login(self,uid,phone):
  client=TelegramClient(StringSession(),API_ID,API_HASH); await client.connect(); sent=await client.send_code_request(phone); self.pending[uid]={'client':client,'phone':phone,'hash':sent.phone_code_hash}
 async def submit_code(self,uid,code):
  p=self.pending.get(uid)
  if not p: raise RuntimeError('Kirish jarayoni topilmadi')
  try: await p['client'].sign_in(phone=p['phone'],code=code.replace('-','').replace(' ',''),phone_code_hash=p['hash'])
  except SessionPasswordNeededError: return '2fa'
  await self.finish(uid,p['client']); self.pending.pop(uid,None); return 'ok'
 async def submit_password(self,uid,password):
  p=self.pending.get(uid)
  if not p: raise RuntimeError('Kirish jarayoni topilmadi')
  await p['client'].sign_in(password=password); await self.finish(uid,p['client']); self.pending.pop(uid,None)
 async def finish(self,uid,client):
  me=await client.get_me(); await save_session(uid,client.session.save()); await set_value(uid,'first_name',me.first_name or ''); await set_value(uid,'last_name',me.last_name or ''); self.clients[uid]=client
 async def restore(self,uid):
  row=await get_user(uid); raw=decrypt_session(row.get('session')) if row else None
  if not raw: return None
  client=TelegramClient(StringSession(raw),API_ID,API_HASH); await client.connect()
  if not await client.is_user_authorized(): await client.disconnect(); return None
  self.clients[uid]=client; return client
 async def get(self,uid): return self.clients.get(uid) or await self.restore(uid)
 async def update_clock(self,uid,text):
  row=await get_user(uid)
  if not row or not row['clock_enabled']: return
  client=await self.get(uid)
  if not client: return
  name=(row['first_name']+' '+row['separator']+' '+format_digits(text,row['font_name'])).strip()
  try: await client(UpdateProfileRequest(first_name=name,last_name=row['last_name'] or ''))
  except FloodWaitError as e: await asyncio.sleep(e.seconds+1); await client(UpdateProfileRequest(first_name=name,last_name=row['last_name'] or ''))
  except Exception: log.exception('Clock update failed for user %s',uid)
 async def update_bio(self,uid,text):
  client=await self.get(uid)
  if not client: return
  try: await client(UpdateProfileRequest(about=text[:70]))
  except FloodWaitError as e: await asyncio.sleep(e.seconds+1); await client(UpdateProfileRequest(about=text[:70]))
  except Exception: log.exception('Bio update failed for user %s',uid)
 async def disconnect(self,uid):
  p=self.pending.pop(uid,None); c=self.clients.pop(uid,None)
  if p: await p['client'].disconnect()
  if c and (not p or c is not p['client']): await c.disconnect()
 async def close(self):
  for uid in set(self.clients)|set(self.pending): await self.disconnect(uid)
manager=UserbotManager()
