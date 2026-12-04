import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PhoneNumberInvalidError, PasswordHashInvalidError
from telethon.tl.functions.users import GetFullUserRequest
from config import ADMIN_ID, API_ID, API_HASH
from db import clear_session, save_session, set_value, get_settings
from services.userbot import userbot
from keyboards import main_menu, back
from datetime import datetime
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)
router = Router()
_clients = {}

class Connect(StatesGroup):
    phone = State()
    code = State()
    password = State()

def owner(uid): return uid == ADMIN_ID

async def delete_user_message(m):
    try: await m.delete()
    except Exception: pass

@router.callback_query(F.data == "connect")
async def connect_start(c: CallbackQuery, state: FSMContext):
    if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q", show_alert=True)
    row = await get_settings()
    if row.get("session"):
        await c.message.edit_text("🟢 Telegram akkauntingiz allaqachon ulangan.", reply_markup=main_menu(True))
        return await c.answer()
    await state.set_state(Connect.phone)
    await c.message.answer("🔐 <b>Telegram akkauntini ulash</b>\n\nTelefon raqamingizni xalqaro formatda yuboring. Masalan: <code>+998901234567</code>\nBekor qilish: /cancel")
    await c.answer()

@router.message(Command("cancel"))
async def cancel(m: Message, state: FSMContext):
    data = await state.get_data()
    client = _clients.pop(m.from_user.id, None)
    if client:
        try: await client.disconnect()
        except Exception: pass
    await state.clear()
    await delete_user_message(m)
    await m.answer("Ulanish bekor qilindi.", reply_markup=main_menu(False))

@router.message(Connect.phone)
async def phone_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id): return
    phone = (m.text or "").strip()
    await delete_user_message(m)
    if not phone.startswith("+") or not phone[1:].isdigit() or len(phone) < 8:
        return await m.answer("Telefon raqamini +998... formatida yuboring.")
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    try:
        await client.connect()
        sent = await client.send_code_request(phone)
        _clients[m.from_user.id] = client
        await state.update_data(phone=phone, phone_code_hash=sent.phone_code_hash)
        await state.set_state(Connect.code)
        await m.answer("📩 Telegram yuborgan tasdiqlash kodini kiriting. Kod xabaringiz avtomatik o‘chiriladi. /cancel — bekor qilish.")
    except PhoneNumberInvalidError:
        await client.disconnect()
        await m.answer("❌ Telefon raqami noto‘g‘ri. Qayta yuboring.")
    except Exception:
        log.exception("Telegram code request failed")
        await client.disconnect()
        await state.clear()
        await m.answer("❌ Kod yuborilmadi. Raqamni va API sozlamalarini tekshirib, qayta urinib ko‘ring.")

@router.message(Connect.code)
async def code_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id): return
    code = (m.text or "").replace(" ", "").strip()
    await delete_user_message(m)
    client = _clients.get(m.from_user.id)
    data = await state.get_data()
    if not client: 
        await state.clear()
        return await m.answer("Ulanish muddati tugadi. /start orqali qayta boshlang.")
    try:
        await client.sign_in(phone=data["phone"], code=code, phone_code_hash=data["phone_code_hash"])
        await finish_connection(m, state, client)
    except SessionPasswordNeededError:
        await state.set_state(Connect.password)
        await m.answer("🔒 Ikki bosqichli himoya yoqilgan. Telegram 2FA parolingizni yuboring. Xabar avtomatik o‘chiriladi. /cancel")
    except PhoneCodeInvalidError:
        await m.answer("❌ Kod noto‘g‘ri. Qayta kiriting.")
    except Exception:
        log.exception("Telegram sign in failed")
        await m.answer("❌ Ulanishda xatolik. /cancel qilib qayta urinib ko‘ring.")

@router.message(Connect.password)
async def password_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id): return
    password = m.text or ""
    await delete_user_message(m)
    client = _clients.get(m.from_user.id)
    if not client:
        await state.clear()
        return await m.answer("Ulanish muddati tugadi. /start orqali qayta boshlang.")
    try:
        await client.sign_in(password=password)
        await finish_connection(m, state, client)
    except PasswordHashInvalidError:
        await m.answer("❌ 2FA paroli noto‘g‘ri. Qayta kiriting.")
    except Exception:
        log.exception("Telegram 2FA failed")
        await m.answer("❌ Ulanishda xatolik. /cancel qilib qayta urinib ko‘ring.")

async def finish_connection(m: Message, state: FSMContext, client: TelegramClient):
    me = await client.get_me()
    full = await client(GetFullUserRequest(me))
    await save_session(client.session.save())
    await set_value("first_name", me.first_name or "")
    await set_value("last_name", me.last_name or "")
    await set_value("original_bio", full.full_user.about or "")
    await set_value("clock_enabled", 1)
    await set_value("timezone", "Asia/Tashkent")
    _clients.pop(m.from_user.id, None)
    await client.disconnect()
    await userbot.close()
    await state.clear()
    now = datetime.now(ZoneInfo("Asia/Tashkent")).strftime("%H:%M")
    await userbot.update_clock(now)
    await m.answer("✅ <b>Akkaunt muvaffaqiyatli ulandi!</b>\n\n🕒 Profil soati yoqildi. Vaqt mintaqasi: Toshkent. Endi bio shablonini tanlashingiz mumkin.", reply_markup=main_menu(True))

@router.message(Command("logout"))
async def logout(m: Message):
    if not owner(m.from_user.id): return
    row = await get_settings()
    if row.get("session"):
        await userbot.update_profile(first_name=row.get("first_name") or "", last_name=row.get("last_name") or "", about=row.get("original_bio") or "")
    await userbot.close()
    await clear_session()
    await set_value("clock_enabled", 0)
    await set_value("bio_enabled", 0)
    await set_value("bio_templates", "[]")
    await m.answer("🔒 Ulanish uzildi. Asl ism va bio tiklandi.", reply_markup=main_menu(False))
