import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton,
    ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton,
)
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import (
    SessionPasswordNeededError, PhoneCodeInvalidError,
    PhoneNumberInvalidError, PasswordHashInvalidError,
    PhoneCodeExpiredError, FloodWaitError, RPCError,
)
from telethon.tl.functions.users import GetFullUserRequest

from config import API_ID, API_HASH, ADMIN_ID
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
    return True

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


def code_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1", callback_data="authcode:digit:1"),
         InlineKeyboardButton(text="2", callback_data="authcode:digit:2"),
         InlineKeyboardButton(text="3", callback_data="authcode:digit:3")],
        [InlineKeyboardButton(text="4", callback_data="authcode:digit:4"),
         InlineKeyboardButton(text="5", callback_data="authcode:digit:5"),
         InlineKeyboardButton(text="6", callback_data="authcode:digit:6")],
        [InlineKeyboardButton(text="7", callback_data="authcode:digit:7"),
         InlineKeyboardButton(text="8", callback_data="authcode:digit:8"),
         InlineKeyboardButton(text="9", callback_data="authcode:digit:9")],
        [InlineKeyboardButton(text="⌫", callback_data="authcode:back"),
         InlineKeyboardButton(text="0", callback_data="authcode:digit:0"),
         InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="authcode:submit")],
        [InlineKeyboardButton(text="🔄 Yangi kod", callback_data="authcode:resend"),
         InlineKeyboardButton(text="❌ Bekor qilish", callback_data="authcode:cancel")],
    ])

def code_panel_text(code=""):
    # Show the digits entered on the inline keypad instead of masking them.
    visible_code = " ".join(code) if code else "—"
    return (
        "📩 <b>Telegram tasdiqlash kodi yuborildi</b>\n\n"
        "⚠️ <b>Kodni xabar qilib yozmang!</b> Telegram bunday kodni avtomatik bekor qiladi.\n"
        "Quyidagi raqamli tugmalar orqali kiriting.\n\n"
        f"Kiritilgan raqamlar: <code>{visible_code}</code> ({len(code)}/8)\n"
        "Tugagach <b>✅ Tasdiqlash</b> tugmasini bosing."
    )

async def show_code_panel(target, count=0):
    await target.answer(code_panel_text(count), reply_markup=code_keyboard())

async def verify_code_callback(c: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    code = data.get("code_buffer", "")
    client = _clients.get(c.from_user.id)
    phone = data.get("phone")
    phone_code_hash = data.get("phone_code_hash")
    if not client or not phone or not phone_code_hash:
        await c.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", show_alert=True)
        await state.clear()
        return
    if not 4 <= len(code) <= 8 or not code.isdigit():
        return await c.answer("Kod 4–8 ta raqamdan iborat bo‘lishi kerak.", show_alert=True)
    await c.answer("Kod tekshirilmoqda…")
    try:
        await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
        await finish_connection(c.message, state, client, uid=c.from_user.id)
    except SessionPasswordNeededError:
        await state.set_state(Connect.password)
        await c.message.edit_text(
            "🔒 <b>Ikki bosqichli himoya yoqilgan.</b>\n"
            "Telegram akkauntingizning 2FA parolini keyingi xabarda yuboring. "
            "Parol xabari avtomatik o‘chiriladi."
        )
    except PhoneCodeInvalidError:
        await state.update_data(code_buffer="")
        await c.message.edit_text(
            "❌ Kod noto‘g‘ri. Yangi kod so‘rang yoki to‘g‘ri kodni tugmalar bilan kiriting.",
            reply_markup=code_keyboard(),
        )
    except PhoneCodeExpiredError:
        await state.update_data(code_buffer="")
        await c.message.edit_text(
            "⌛ Telegram bu kodni yaroqsiz deb topdi. Yangi kod so‘rang. "
            "Kodni hech qachon xabar qilib yozmang — faqat pastdagi tugmalardan foydalaning.",
            reply_markup=code_keyboard(),
        )
    except FloodWaitError as exc:
        await c.message.edit_text(f"⏳ Telegram vaqtincha chekladi. {exc.seconds} soniya kuting.")
    except Exception as exc:
        log.exception("Telegram sign-in via inline keypad failed")
        await c.message.edit_text(
            f"❌ Tasdiqlashda xatolik ({type(exc).__name__}). /cancel qilib qayta urinib ko‘ring."
        )

async def delete_user_message(m):
    try:
        await m.delete()
    except Exception:
        pass

@router.callback_query(F.data == "connect")
async def connect_start(c: CallbackQuery, state: FSMContext):
    if not owner(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    row = await get_settings(c.from_user.id)
    if row.get("session"):
        await c.message.answer("🟢 Telegram akkauntingiz allaqachon ulangan.", reply_markup=main_menu(True, c.from_user.id == ADMIN_ID))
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
    await m.answer("🏠 Bosh menyu", reply_markup=main_menu(False, m.from_user.id == ADMIN_ID))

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
        await state.update_data(code_buffer="")
        await m.answer(code_panel_text(""), reply_markup=code_keyboard())
    except PhoneNumberInvalidError:
        await client.disconnect()
        await state.set_state(Connect.phone)
        await m.answer("❌ Telegram bu telefon raqamini qabul qilmadi. Kontaktni qayta ulashing.", reply_markup=phone_keyboard())
    except FloodWaitError as exc:
        await client.disconnect()
        await state.clear()
        await m.answer(f"⏳ Juda ko‘p urinish bo‘ldi. {exc.seconds} soniyadan keyin qayta urinib ko‘ring.", reply_markup=main_menu(False, m.from_user.id == ADMIN_ID))
    except RPCError as exc:
        await client.disconnect()
        await state.clear()
        log.exception("Telegram send-code RPC error")
        await m.answer(f"❌ Telegram kod yuborishni rad etdi ({type(exc).__name__}). API_ID/API_HASH sozlamalarini tekshiring.", reply_markup=main_menu(False, m.from_user.id == ADMIN_ID))
    except Exception as exc:
        await client.disconnect()
        await state.clear()
        log.exception("Telegram send-code failed")
        await m.answer(f"❌ Kod yuborilmadi ({type(exc).__name__}). Server logini tekshirish kerak.", reply_markup=main_menu(False, m.from_user.id == ADMIN_ID))

@router.message(Command("format"), Connect.code)
async def code_format_help(m: Message):
    if not owner(m.from_user.id):
        return
    await m.answer(
        "🔢 <b>Kodni xavfsiz kiritish</b>\n\n"
        "Telegram yuborgan eng oxirgi kodni faqat shu chatdagi raqamli inline tugmalar orqali kiriting.\n"
        "Kodni xabar qilib yozmang — Telegram uni avtomatik bekor qilishi mumkin.\n"
        "Tasdiqlash uchun <b>✅ Tasdiqlash</b> tugmasini bosing."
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
        return await m.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", reply_markup=main_menu(False, m.from_user.id == ADMIN_ID))
    try:
        sent = await client.send_code_request(phone)
        await state.update_data(phone_code_hash=sent.phone_code_hash)
        await state.update_data(code_buffer="")
        await m.answer("📩 Yangi kod yuborildi. Eski kod ishlamaydi. Kodni quyidagi raqamli tugmalar bilan kiriting — xabar qilib yozmang.", reply_markup=code_keyboard())
    except FloodWaitError as exc:
        await m.answer(f"⏳ Telegram vaqtincha chekladi. {exc.seconds} soniya kuting.")
    except Exception as exc:
        log.exception("Telegram resend-code failed")
        await m.answer(f"❌ Yangi kod yuborilmadi ({type(exc).__name__}). /cancel qilib qayta urinib ko‘ring.")

@router.message(Connect.code)
async def code_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    # Telegram invalidates login codes that are typed/sent as chat messages.
    # Never pass text entered here to Telethon.
    await delete_user_message(m)
    await m.answer(
        "⚠️ <b>Kodni xabar qilib yubormang!</b> Telegram bunday kodni avtomatik bekor qiladi.\n"
        "Yangi kod uchun /resend yuboring, so‘ng kodni faqat botdagi raqamli tugmalar bilan kiriting."
    )

@router.callback_query(F.data.startswith("authcode:"))
async def code_keypad(c: CallbackQuery, state: FSMContext):
    if not owner(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    if await state.get_state() != Connect.code.state:
        return await c.answer("Kod kiritish jarayoni faol emas. /start orqali qayta boshlang.", show_alert=True)
    action = c.data.split(":")
    data = await state.get_data()
    code = data.get("code_buffer", "")

    if len(action) == 3 and action[1] == "digit" and action[2].isdigit():
        if len(code) >= 8:
            return await c.answer("Ko‘pi bilan 8 ta raqam.")
        code += action[2]
        await state.update_data(code_buffer=code)
        await c.answer()
        return await c.message.edit_text(code_panel_text(code), reply_markup=code_keyboard())

    if len(action) == 2 and action[1] == "back":
        code = code[:-1]
        await state.update_data(code_buffer=code)
        await c.answer()
        return await c.message.edit_text(code_panel_text(code), reply_markup=code_keyboard())

    if len(action) == 2 and action[1] == "submit":
        return await verify_code_callback(c, state)

    if len(action) == 2 and action[1] == "resend":
        client = _clients.get(c.from_user.id)
        phone = data.get("phone")
        if not client or not phone:
            await c.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", show_alert=True)
            return
        try:
            sent = await client.send_code_request(phone)
            await state.update_data(phone_code_hash=sent.phone_code_hash, code_buffer="")
            await c.answer("Yangi kod so‘raldi.")
            return await c.message.edit_text(
                code_panel_text(""),
                reply_markup=code_keyboard(),
            )
        except FloodWaitError as exc:
            return await c.answer(f"{exc.seconds} soniya kuting.", show_alert=True)
        except Exception as exc:
            log.exception("Inline keypad resend failed")
            return await c.answer(f"Kod yuborilmadi ({type(exc).__name__}).", show_alert=True)

    if len(action) == 2 and action[1] == "cancel":
        await cleanup_client(c.from_user.id)
        await state.clear()
        await c.answer("Ulanish bekor qilindi.")
        return await c.message.edit_text("❌ Ulanish bekor qilindi.")

    await c.answer("Noma’lum amal.", show_alert=True)

@router.message(Connect.password)
async def password_received(m: Message, state: FSMContext):
    if not owner(m.from_user.id):
        return
    password = m.text or ""
    await delete_user_message(m)
    client = _clients.get(m.from_user.id)
    if not client:
        await state.clear()
        return await m.answer("Ulanish sessiyasi tugagan. /start orqali qayta boshlang.", reply_markup=main_menu(False, m.from_user.id == ADMIN_ID))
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

async def finish_connection(m: Message, state: FSMContext, client: TelegramClient, uid=None):
    uid = uid or m.from_user.id
    try:
        me = await client.get_me()
        # Persist the authorized session before requesting optional profile metadata.
        await save_session(client.session.save(), uid)
        original_bio = ""
        try:
            full = await client(GetFullUserRequest(me))
            original_bio = full.full_user.about or ""
        except Exception:
            log.exception("Could not read original Telegram bio; keeping it empty")
        await set_value("first_name", me.first_name or "", uid)
        await set_value("last_name", me.last_name or "", uid)
        await set_value("original_bio", original_bio, uid)
        await set_value("clock_enabled", 1, uid)
        await set_value("timezone", "Asia/Tashkent", uid)
        await state.clear()
        await cleanup_client(uid)
        await userbot.close(uid)
        now = datetime.now(ZoneInfo("Asia/Tashkent")).strftime("%H:%M")
        await userbot.update_clock(uid, now)
        await m.answer(
            "✅ <b>Telegram akkauntingiz muvaffaqiyatli ulandi!</b>\n\n"
            "🕒 Profil soati yoqildi.\n🌍 Vaqt mintaqasi: Toshkent.\n"
            "Endi bio shablonlarini tanlashingiz mumkin.",
            reply_markup=main_menu(True, uid == ADMIN_ID),
        )
    except Exception:
        log.exception("Could not finalize Telegram account connection")
        await m.answer("Akkaunt tasdiqlandi, lekin sozlash yakunlanmadi. /cancel emas, administrator loglarini tekshirsin.")

@router.message(Command("logout"))
async def logout(m: Message):
    uid = m.from_user.id
    row = await get_settings(uid)
    if row.get("session"):
        restored = await userbot.update_profile(
            uid,
            first_name=row.get("first_name") or "",
            last_name=row.get("last_name") or "",
            about=row.get("original_bio") or "",
        )
        if not restored:
            return await m.answer("❌ Profilni asl holiga qaytarib bo‘lmadi. Sessiya xavfsizlik uchun saqlab qolindi; keyinroq qayta urinib ko‘ring.")
    await userbot.close(uid)
    await clear_session(uid)
    await set_value("clock_enabled", 0, uid)
    await set_value("bio_enabled", 0, uid)
    await set_value("bio_templates", "[]", uid)
    await m.answer("🔒 Ulanish uzildi. Asl ism va bio tiklandi.", reply_markup=ReplyKeyboardRemove())
    await m.answer("🏠 Bosh menyu", reply_markup=main_menu(False, uid == ADMIN_ID))


@router.callback_query(F.data == "logout_confirm")
async def logout_confirm(c: CallbackQuery):
    row = await get_settings(c.from_user.id)
    if not row.get("session"):
        await c.answer("Ulangan akkaunt topilmadi.", show_alert=True)
        return
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Ha, akkauntni uzish", callback_data="logout_yes")],
        [InlineKeyboardButton(text="⬅️ Bekor qilish", callback_data="settings")],
    ])
    await c.message.edit_text(
        "⚠️ <b>Telegram akkauntini uzmoqchimisiz?</b>\n\n"
        "Asl ism va bio tiklanadi, soat va bio sanagichlari to‘xtaydi.",
        reply_markup=markup,
    )
    await c.answer()

@router.callback_query(F.data == "logout_yes")
async def logout_confirmed(c: CallbackQuery):
    uid = c.from_user.id
    row = await get_settings(uid)
    if row.get("session"):
        restored = await userbot.update_profile(
            uid,
            first_name=row.get("first_name") or "",
            last_name=row.get("last_name") or "",
            about=row.get("original_bio") or "",
        )
        if not restored:
            return await c.answer("Profilni tiklab bo‘lmadi. Sessiya o‘chirilmaydi.", show_alert=True)
    await userbot.close(uid)
    await clear_session(uid)
    await set_value("clock_enabled", 0, uid)
    await set_value("bio_enabled", 0, uid)
    await set_value("bio_templates", "[]", uid)
    await c.message.edit_text(
        "🔒 <b>Telegram akkaunti uzildi.</b> Asl ism va bio tiklandi.",
        reply_markup=main_menu(False, uid == ADMIN_ID),
    )
    await c.answer("Akkaunt uzildi")
