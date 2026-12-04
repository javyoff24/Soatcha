from aiogram import Router,F
from aiogram.filters import CommandStart,Command
from aiogram.types import Message,CallbackQuery
from config import ADMIN_ID
from keyboards import main_menu,settings_menu,back
from db import get_settings
router=Router()
def allowed(uid): return uid==ADMIN_ID
@router.message(CommandStart())
async def start(m:Message):
 if not allowed(m.from_user.id): return await m.answer("⛔ Bu bot shaxsiy foydalanish uchun.")
 await m.answer("👋 Assalomu alaykum! <b>Soatcha</b> tayyor. Profil soati va bio sanagichlarini boshqarish uchun sozlamalarni oching.",reply_markup=main_menu())
@router.callback_query(F.data=="home")
async def home(c:CallbackQuery):
 if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await c.message.edit_text("🏠 <b>Soatcha bosh menyusi</b>",reply_markup=main_menu()); await c.answer()
@router.callback_query(F.data=="help")
async def help_page(c:CallbackQuery):
 if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await c.message.edit_text("ℹ️ <b>Yordam</b>\n\n🕒 Soat — profilingiz ismi oxirida ko‘rinadi.\n📝 Bio — sana bo‘yicha qolgan kunlarni chiqaradi.\n\nLogin kodi va 2FA paroli botga yuborilmaydi: hisob faqat server terminalida ulanadi. Session shifrlangan holda saqlanadi. /logout ulanishni uzadi.",reply_markup=back("home")); await c.answer()
@router.callback_query(F.data=="settings")
async def settings(c:CallbackQuery):
 if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await c.message.edit_text("⚙️ <b>Sozlamalar</b>",reply_markup=settings_menu(await get_settings())); await c.answer()
@router.message(Command("settings"))
async def settings_cmd(m:Message):
 if not allowed(m.from_user.id): return
 await m.answer("⚙️ <b>Sozlamalar</b>",reply_markup=settings_menu(await get_settings()))
