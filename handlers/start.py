from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from config import ADMIN_ID
from keyboards import main_menu, settings_menu, back, bio_templates
from db import get_settings

router = Router()
def allowed(uid): return uid == ADMIN_ID

@router.message(CommandStart())
async def start(m: Message):
    if not allowed(m.from_user.id):
        return await m.answer("⛔ Bu bot shaxsiy foydalanish uchun.")
    row = await get_settings()
    connected = bool(row.get("session"))
    if connected:
        text = "👋 <b>Soatcha</b>ga xush kelibsiz! Akkauntingiz ulangan. Soat va bio sozlamalarini boshqarishingiz mumkin."
    else:
        text = ("👋 <b>Soatcha</b>ga xush kelibsiz!\n\n"
                "Boshlash uchun avval Telegram akkauntingizni ulang. Ulangandan so‘ng profil soati avtomatik yoqiladi. "
                "Keyin bio shablonlaridan foydalanishingiz mumkin.")
    await m.answer(text, reply_markup=main_menu(connected))

@router.callback_query(F.data == "home")
async def home(c: CallbackQuery):
    if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q", show_alert=True)
    row = await get_settings()
    await c.message.edit_text("🏠 <b>Soatcha bosh menyusi</b>", reply_markup=main_menu(bool(row.get("session"))))
    await c.answer()

@router.callback_query(F.data == "help")
async def help_page(c: CallbackQuery):
    if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q", show_alert=True)
    await c.message.edit_text(
        "ℹ️ <b>Yordam</b>\n\n🔐 Avval Telegram akkauntingizni ulang.\n"
        "🕒 Soat — profilingiz ismi oxirida ko‘rinadi.\n"
        "📝 Bio — Ramazon, Yangi yil va boshqa sanalargacha qolgan kunlarni ko‘rsatadi.\n\n"
        "Login kodi va 2FA parolini faqat o‘zingiz yuboring. Bot ularni logga yozmaydi; "
        "session shifrlangan holda saqlanadi. Ishonchingiz komil bo‘lmasa, ulanishni bekor qiling.",
        reply_markup=back("home"))
    await c.answer()

@router.callback_query(F.data == "settings")
async def settings(c: CallbackQuery):
    if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q", show_alert=True)
    row = await get_settings()
    if not row.get("session"):
        await c.message.edit_text("Avval Telegram akkauntingizni ulang.", reply_markup=main_menu(False))
    else:
        await c.message.edit_text("⚙️ <b>Sozlamalar</b>", reply_markup=settings_menu(row))
    await c.answer()

@router.message(Command("settings"))
async def settings_cmd(m: Message):
    if not allowed(m.from_user.id): return
    row = await get_settings()
    if not row.get("session"):
        return await m.answer("Avval Telegram akkauntingizni ulang.", reply_markup=main_menu(False))
    await m.answer("⚙️ <b>Sozlamalar</b>", reply_markup=settings_menu(row))

@router.callback_query(F.data == "bio_templates")
async def templates(c: CallbackQuery):
    if not allowed(c.from_user.id): return await c.answer("Ruxsat yo‘q", show_alert=True)
    row = await get_settings()
    if not row.get("session"):
        await c.answer("Avval akkauntni ulang", show_alert=True); return
    await c.message.edit_text("📝 <b>Bio shablonlari</b>\nKerakli sanagichni tanlang:", reply_markup=bio_templates())
    await c.answer()
