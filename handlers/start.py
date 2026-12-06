from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from config import ADMIN_ID
from keyboards import main_menu, settings_menu, back, bio_templates
from db import get_settings, list_users

router=Router()
def is_admin(uid): return uid==ADMIN_ID

async def admin_text():
    users=await list_users()
    total=len(users); connected=sum(x["connected"] for x in users)
    clocks=sum(x["clock_enabled"] for x in users)
    bios=sum(x["bio_enabled"] for x in users)
    return ("🛡 <b>Soatcha — Admin panel</b>\n\n"
            f"👥 Foydalanuvchilar: <b>{total}</b>\n"
            f"🔗 Ulangan akkauntlar: <b>{connected}</b>\n"
            f"🕒 Faol soatlar: <b>{clocks}</b>\n"
            f"📝 Faol bio: <b>{bios}</b>\n\n"
            "Har bir foydalanuvchi faqat o‘z Telegram akkaunti va sozlamalarini boshqaradi.")

@router.message(CommandStart())
async def start(m:Message):
    row=await get_settings(m.from_user.id)
    connected=bool(row.get("session"))
    text=("👋 <b>Soatcha</b>ga xush kelibsiz!\n\n"
          "Telegram profilingizga har daqiqada yangilanadigan soat qo‘shing, shrift va mintaqani tanlang, bio sanagichlarini sozlang.\n"
          "Boshlash uchun o‘z Telegram akkauntingizni ulang." if not connected else
          "👋 <b>Soatcha</b>ga xush kelibsiz! Akkauntingiz ulangan. Sozlamalarni boshqarishingiz mumkin.")
    await m.answer(text,reply_markup=main_menu(connected,is_admin(m.from_user.id)))

@router.callback_query(F.data=="admin")
async def admin_callback(c:CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
    await c.message.edit_text(await admin_text(),reply_markup=InlineKeyboardMarkup(inline_keyboard=[\n        [InlineKeyboardButton(text="👥 Foydalanuvchilar",callback_data="admin_users")],\n        [InlineKeyboardButton(text="📢 Broadcast",callback_data="adm:broadcast")],\n        [InlineKeyboardButton(text="📊 Statistika",callback_data="adm:stats")],\n        [InlineKeyboardButton(text="📜 Admin loglari",callback_data="adm:logs")],\n        [InlineKeyboardButton(text="⬅️ Bosh menyu",callback_data="home")],\n    ]))
    await c.answer()

@router.message(Command("admin"))
async def admin_command(m:Message):
    if not is_admin(m.from_user.id): return
    await m.answer(await admin_text(),reply_markup=InlineKeyboardMarkup(inline_keyboard=[\n        [InlineKeyboardButton(text="👥 Foydalanuvchilar",callback_data="admin_users")],\n        [InlineKeyboardButton(text="📢 Broadcast",callback_data="adm:broadcast")],\n        [InlineKeyboardButton(text="📊 Statistika",callback_data="adm:stats")],\n        [InlineKeyboardButton(text="📜 Admin loglari",callback_data="adm:logs")],\n        [InlineKeyboardButton(text="⬅️ Bosh menyu",callback_data="home")],\n    ]))

@router.callback_query(F.data=="home")
async def home(c:CallbackQuery):
    row=await get_settings(c.from_user.id)
    await c.message.edit_text("🏠 <b>Soatcha bosh menyusi</b>",reply_markup=main_menu(bool(row.get("session")),is_admin(c.from_user.id)))
    await c.answer()

@router.callback_query(F.data=="help")
async def help_page(c:CallbackQuery):
    await c.message.edit_text(
        "ℹ️ <b>Yordam</b>\n\n🔐 O‘z Telegram akkauntingizni ulang.\n"
        "🕒 Soat profilingiz ismida har daqiqada yangilanadi.\n"
        "🌍 Mintaqa, 🔣 ajratgich va 🔢 shriftni tanlang.\n"
        "📝 Bio sanagichlari sizning akkauntingizda ishlaydi.\n\n"
        "Login kodi va 2FA parolini hech kimga bermang. Har bir foydalanuvchining sessioni alohida shifrlanadi.",
        reply_markup=back("home"))
    await c.answer()

@router.callback_query(F.data=="settings")
async def settings(c:CallbackQuery):
    row=await get_settings(c.from_user.id)
    if not row.get("session"):
        await c.message.edit_text("Avval Telegram akkauntingizni ulang.",reply_markup=main_menu(False,is_admin(c.from_user.id)))
    else:
        await c.message.edit_text("⚙️ <b>Sozlamalar</b>",reply_markup=settings_menu(row))
    await c.answer()

@router.message(Command("settings"))
async def settings_cmd(m:Message):
    row=await get_settings(m.from_user.id)
    if not row.get("session"): return await m.answer("Avval Telegram akkauntingizni ulang.",reply_markup=main_menu(False,is_admin(m.from_user.id)))
    await m.answer("⚙️ <b>Sozlamalar</b>",reply_markup=settings_menu(row))

@router.callback_query(F.data=="bio_templates")
async def templates(c:CallbackQuery):
    row=await get_settings(c.from_user.id)
    if not row.get("session"): return await c.answer("Avval akkauntni ulang",show_alert=True)
    await c.message.edit_text("📝 <b>Bio shablonlari</b>\nKerakli sanagichni tanlang:",reply_markup=bio_templates())
    await c.answer()

@router.message(Command("adminusers"))
async def admin_users(m:Message):
    if not is_admin(m.from_user.id): return
    users=await list_users()
    if not users: return await m.answer("Hozircha foydalanuvchilar yo‘q.")
    lines=[]
    for item in users[:40]:
        status="🟢 ulangan" if item["connected"] else "⚪️ ulanmagan"
        lines.append(f"• <code>{item['user_id']}</code> — {status}")
    await m.answer("👥 <b>Foydalanuvchilar</b>\n\n"+"\n".join(lines))

@router.message(Command("autoreply"))
async def auto_reply_command(m: Message):
    row = await get_settings(m.from_user.id)
    if not row.get("session"):
        return await m.answer("Avval Telegram akkauntingizni ulang.")
    from handlers.autoreply import auto_reply_menu
    await m.answer("🤖 <b>Auto Reply</b>", reply_markup=auto_reply_menu(row))
