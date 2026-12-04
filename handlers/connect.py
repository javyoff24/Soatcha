import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton,
    ReplyKeyboardRemove,
)
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import (
    SessionPasswordNeededError, PhoneCodeInvalidError,
    PhoneNumberInvalidError, PasswordHashInvalidError,
    PhoneCodeExpiredError, FloodWaitError, RPCError,
)
from telethon.tl.functions.users import GetFullUserRequest

from config import ADMIN_ID, API_ID, API_HASH
from db import clear_session, save_session, set_value, get_settings
from services.userbot import userbot
from keyboards import main_menu

log = logging.getLogger(__name__)
router = Router()
_clients = {}

class Connect(StatesGroup):
    phone = State()
    code = State()
    password = State()

def owner(uid):
    return uid == ADMIN_ID

def phone_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamimni ulashish", request_contact=True)],
                  [KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Telefon raqamingizni ulashing",
    )

async def cleanup_client(uid):
    client = _clients.pop(uid, None)
    if client:
        try:
            await client.disconnect()
        except Exception:
            log.exception("Failed to disconnect temporary auth client")

async def delete_user_message(m):
    try:
        await m.delete()
    except Exception:
        pass

@router.callback_query(F.data == "connect")
async def connect_start(c: CallbackQuery, state: FSMContext):
    if not owner(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    row = await get_settings()
    if row.get("session"):
        await c.message.answer("🟢 Telegram akkauntingiz allaqachon ulangan.", reply_markup=main_menu(True))
        return await c.answer()
    await cleanup_client(c.from_user.id)
    await state.clear()
    await state.set_state(Connect.phone)
    await c.message.answer(
        "🔐 <b>Telegram akkauntini ulash</b>\n\n"
        "Quyidagi tugmani bosib, o‘zingizning telefon raqamingizni ulashing. "
        "Faqat o‘z akkauntingiz kontaktini yuboring.",
        reply_markup=phone_keyboard(),
    )
    await c.answer()

@router.message(Command("cancel"))
@router.message(F.text == "❌ Bekor qilish")
async def cancel(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    await cleanup_client(m.from_user.id)
    await state.clear()
    await m.answer("Ulanish bekor qilindi.", reply_markup=ReplyKeyboardRemove())
    await m.answer("🏠 Bosh menyu", reply_markup=main_menu(False))

@router.message(Connect.phone)
async def phone_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    if not m.contact:
        return await m.answer("📱 Telefon raqamingizni yuborish uchun pastdagi <b>Telefon raqamimni ulashish</b> tugmasini bosing.", reply_markup=phone_keyboard())
    if m.contact.user_id and m.contact.user_id != m.from_user.id:
        return await m.answer("❌ Boshqa odamning raqamini yubormang. O‘z akkauntingiz kontaktini ulashing.", reply_markup=phone_keyboard())

    phone = (m.contact.phone_number or "").replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    if not phone.startswith("+"):
        phone = "+" + phone
    if not phone[1:].isdigit() or len(phone) < 8:
        return await m.answer("❌ Kontakt raqami noto‘g‘ri. Qayta ulashing.", reply_markup=phone_keyboard())

    await state.update_data(phone=phone)
    await m.answer("⏳ Telegram bilan xavfsiz ulanish ochilmoqda…", reply_markup=ReplyKeyboardRemove())
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    try:
        await client.connect()
        sent = await client.send_code_request(phone)
        _clients[m.from_user.id] = client
        await state.update_data(phone_code_hash=sent.phone_code_hash)
        await state.set_state(Connect.code)
        await m.answer(
            "📩 <b>Tasdiqlash kodi yuborildi.</b>\n\n"
            "Telegram ilovasidagi kodni bo‘sh joysiz kiriting. Masalan: <code>44455</code>\n"
            "Kod xabari maxfiylik uchun o‘chiriladi. /resend — yangi kod so‘rash, /cancel — bekor qilish."
        )
    except PhoneNumberInvalidError:
        await client.disconnect()
        await state.set_state(Connect.phone)
        await m.answer("❌ Telegram bu telefon raqamini qabul qilmadi. Kontaktni qayta ulashing.", reply_markup=phone_keyboard())
    except FloodWaitError as exc:
        await client.disconnect()
        await state.clear()
        await m.answer(f"⏳ Juda ko‘p urinish bo‘ldi. {exc.seconds} soniyadan keyin qayta urinib ko‘ring.", reply_markup=main_menu(False))
    except RPCError as exc:
        await client.disconnect()
        await state.clear()
        log.exception("Telegram send-code RPC error")
        await m.answer(f"❌ Telegram kod yuborishni rad etdi ({type(exc).__name__}). API_ID/API_HASH sozlamalarini tekshiring.", reply_markup=main_menu(False))
    except Exception as exc:
        await client.disconnect()
        await state.clear()
        log.exception("Telegram send-code failed")
        await m.answer(f"❌ Kod yuborilmadi ({type(exc).__name__}). Server logini tekshirish kerak.", reply_markup=main_menu(False))

@router.message(Command("format"), Connect.code)
async def code_format_help(m: Message):
    if not owner(m.from_user.id):
        return
    await m.answer(
        "🔢 <b>Kodni kiritish formati</b>\n\n"
        "Faqat Telegram yuborgan eng oxirgi kodni yuboring.\n"
        "Misol: <code>48291</code>\n"
        "Faqat raqamlar, bo‘sh joysiz. + belgi yoki boshqa matn kerak emas.\n\n"
        "Kod eskirgan bo‘lsa /resend ni bir marta yuboring."
    )

@router.message(Command("resend"), Connect.code)
async def resend_code(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    client = _clients.get(m.from_user.id)
    data = await state.get_data()
    phone = data.get("phone")
    if not client or not phone:
        await state.clear()
        return await m.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", reply_markup=main_menu(False))
    try:
        sent = await client.send_code_request(phone)
        await state.update_data(phone_code_hash=sent.phone_code_hash)
        await m.answer("📩 Yangi kod yuborildi. Endi faqat shu eng oxirgi kodni kiriting. Eski kod ishlamaydi. /resend ni qayta-qayta bosmang.")
    except FloodWaitError as exc:
        await m.answer(f"⏳ Telegram vaqtincha chekladi. {exc.seconds} soniya kuting.")
    except Exception as exc:
        log.exception("Telegram resend-code failed")
        await m.answer(f"❌ Yangi kod yuborilmadi ({type(exc).__name__}). /cancel qilib qayta urinib ko‘ring.")

@router.message(Connect.code)
async def code_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    code = (m.text or "").replace(" ", "").replace("-", "").strip()
    await delete_user_message(m)
    if not code.isdigit() or not 4 <= len(code) <= 8:
        return await m.answer("❌ Kod formati noto‘g‘ri. Faqat 4–8 xonali raqam kiriting. Masalan: <code>48291</code>. Bo‘sh joy, + belgi yoki matn yozmang.")
    client = _clients.get(m.from_user.id)
    data = await state.get_data()
    if not client or not data.get("phone"):
        await state.clear()
        return await m.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", reply_markup=main_menu(False))
    try:
        phone_code_hash = data.get("phone_code_hash")
        if not phone_code_hash:
            return await m.answer("⚠️ Kod so‘rovi ma’lumoti topilmadi. /resend buyrug‘ini bir marta yuboring.")
        log.info("Verifying Telegram login code; code length=%s, hash_present=%s", len(code), bool(phone_code_hash))
        await client.sign_in(
            phone=data["phone"],
            code=code,
            phone_code_hash=phone_code_hash,
        )
        await finish_connection(m, state, client)
    except SessionPasswordNeededError:
        await state.set_state(Connect.password)
        await m.answer("🔒 <b>Ikki bosqichli himoya yoqilgan.</b>\nTelegram akkauntingizning 2FA parolini yuboring. Xabar darhol o‘chiriladi. /cancel — bekor qilish.")
    except PhoneCodeInvalidError:
        await m.answer("❌ Kod noto‘g‘ri. Telegram yuborgan eng oxirgi kodni qayta kiriting.")
    except PhoneCodeExpiredError:
        log.warning("Telegram rejected the submitted login code as expired; keeping connection open for a fresh code")
        await m.answer("⌛ Bu kod eskirgan yoki oldingi so‘rovga tegishli. /resend ni bir marta yuboring, Telegram yuborgan YANGI kodni kiriting. Eski kodni ishlatmang.")
    except FloodWaitError as exc:
        await m.answer(f"⏳ Juda ko‘p urinish. {exc.seconds} soniya kuting, so‘ng /cancel qilib qayta boshlang.")
    except Exception as exc:
        log.exception("Telegram sign-in failed")
        await m.answer(f"❌ Kodni tekshirishda xatolik ({type(exc).__name__}). Kodni qayta tekshiring yoki /cancel qiling.")

@router.message(Connect.password)
async def password_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    password = m.text or ""
    await delete_user_message(m)
    client = _clients.get(m.from_user.id)
    if not client:
        await state.clear()
        return await m.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", reply_markup=main_menu(False))
    try:
        await client.sign_in(password=password)
        await finish_connection(m, state, client)
    except PasswordHashInvalidError:
        await m.answer("❌ 2FA paroli noto‘g‘ri. Qayta kiriting.")
    except FloodWaitError as exc:
        await m.answer(f"⏳ Juda ko‘p urinish. {exc.seconds} soniya kuting.")
    except Exception as exc:
        log.exception("Telegram 2FA failed")
        await m.answer(f"❌ 2FA tekshiruvida xatolik ({type(exc).__name__}). /cancel qilib qayta urinib ko‘ring.")

async def finish_connection(m: Message, state: FSMContext, client: TelegramClient):
    uid = m.from_user.id
    try:
        me = await client.get_me()
        # Persist the authorized session before requesting optional profile metadata.
        await save_session(client.session.save())
        original_bio = ""
        try:
            full = await client(GetFullUserRequest(me))
            original_bio = full.full_user.about or ""
        except Exception:
            log.exception("Could not read original Telegram bio; keeping it empty")
        await set_value("first_name", me.first_name or "")
        await set_value("last_name", me.last_name or "")
        await set_value("original_bio", original_bio)
        await set_value("clock_enabled", 1)
        await set_value("timezone", "Asia/Tashkent")
        await state.clear()
        await cleanup_client(uid)
        await userbot.close()
        now = datetime.now(ZoneInfo("Asia/Tashkent")).strftime("%H:%M")
        await userbot.update_clock(now)
        await m.answer(
            "✅ <b>Telegram akkauntingiz muvaffaqiyatli ulandi!</b>\n\n"
            "🕒 Profil soati yoqildi.\n🌍 Vaqt mintaqasi: Toshkent.\n"
            "Endi bio shablonlarini tanlashingiz mumkin.",
            reply_markup=main_menu(True),
        )
    except Exception:
        log.exception("Could not finalize Telegram account connection")
        await m.answer("Akkaunt tasdiqlandi, lekin sozlash yakunlanmadi. /cancel emas, administrator loglarini tekshirsin.")

@router.message(Command("logout"))
async def logout(m: Message):
    if not owner(m.from_user.id):
        return
    row = await get_settings()
    if row.get("session"):
        await userbot.update_profile(
            first_name=row.get("first_name") or "",
            last_name=row.get("last_name") or "",
            about=row.get("original_bio") or "",
        )
    await userbot.close()
    await clear_session()
    await set_value("clock_enabled", 0)
    await set_value("bio_enabled", 0)
    await set_value("bio_templates", "[]")
    await m.answer("🔒 Ulanish uzildi. Asl ism va bio tiklandi.", reply_markup=ReplyKeyboardRemove())
    await m.answer("🏠 Bosh menyu", reply_markup=main_menu(False))
