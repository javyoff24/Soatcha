import asyncio,getpass
from telethon import TelegramClient
from telethon.sessions import StringSession
from config import API_ID,API_HASH
from db import init_db,save_session,set_value
async def main():
 await init_db()
 phone=input("Userbot hisobining telefon raqami: ").strip()
 client=TelegramClient(StringSession(),API_ID,API_HASH)
 await client.start(phone=phone,password=lambda:getpass.getpass("2FA paroli (agar yoqilgan bo‘lsa): "))
 me=await client.get_me()
 await save_session(client.session.save())
 await set_value("first_name",me.first_name or "")
 await set_value("last_name",me.last_name or "")
 await set_value("original_bio",me.about or "")
 print("Session shifrlangan holda saqlandi. Hisob:",me.first_name)
 await client.disconnect()
if __name__=="__main__": asyncio.run(main())
