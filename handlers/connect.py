from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from config import ADMIN_ID
from db import clear_session,set_value,get_settings
from services.userbot import userbot
router=Router()
@router.message(Command("logout"))
async def logout(m:Message):
 if m.from_user.id!=ADMIN_ID: return
 row=await get_settings()
 if row.get("session"):
  await userbot.update_profile(first_name=row.get("first_name") or "",last_name=row.get("last_name") or "",about=row.get("original_bio") or "")
 await userbot.close()
 await clear_session()
 await set_value("clock_enabled",0)
 await set_value("bio_enabled",0)
 await set_value("bio_templates","[]")
 await m.answer("🔒 Ulanish uzildi. Asl ism va bio tiklandi; saqlangan session va avtomatik sozlamalar o‘chirildi.")
