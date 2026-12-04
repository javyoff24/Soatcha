from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from config import ADMIN_ID
from db import clear_session,set_value
from services.userbot import userbot
router=Router()
@router.message(Command("logout"))
async def logout(m:Message):
 if m.from_user.id!=ADMIN_ID: return
 await userbot.close()
 await clear_session()
 await set_value("clock_enabled",0)
 await set_value("bio_enabled",0)
 await set_value("bio_templates","[]")
 await m.answer("🔒 Userbot ulanishi uzildi. Saqlangan session va avtomatik sozlamalar o‘chirildi.")
