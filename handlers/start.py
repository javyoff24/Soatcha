from aiogram import Router,F
from aiogram.filters import CommandStart,Command
from aiogram.types import Message,CallbackQuery
from db import ensure_user,get_user
from keyboards import main_menu,settings_menu,back
router=Router()
@router.message(CommandStart())
async def start(m:Message):
 await ensure_user(m.from_user.id); await m.answer('👋 Assalomu alaykum! Men <b>Soatcha</b> botiman.\n\nIsmingizga jonli soat qo‘shaman va bio sanagichlarini avtomatik yangilayman.',reply_markup=main_menu())
@router.callback_query(F.data=='home')
async def home(c:CallbackQuery): await c.message.edit_text('🏠 <b>Soatcha bosh menyusi</b>',reply_markup=main_menu()); await c.answer()
@router.callback_query(F.data=='help')
async def help_page(c:CallbackQuery):
 await c.message.edit_text('ℹ️ <b>Yordam</b>\n🔐 Ulanish — Telegram hisobingizni ulang.\n🕒 Soat — ismingiz oxirida ko‘rinadi.\n📝 Bio — sanagich shablonlari.\n\nSession shifrlanadi. Kod va parol saqlanmaydi. /logout barcha ma’lumotni o‘chiradi.',reply_markup=back('home')); await c.answer()
@router.callback_query(F.data=='settings')
async def settings(c:CallbackQuery): await c.message.edit_text('⚙️ <b>Sozlamalar</b>',reply_markup=settings_menu(await get_user(c.from_user.id))); await c.answer()
@router.message(Command('settings'))
async def settings_cmd(m:Message): await ensure_user(m.from_user.id); await m.answer('⚙️ <b>Sozlamalar</b>',reply_markup=settings_menu(await get_user(m.from_user.id)))
