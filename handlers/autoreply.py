import json
from datetime import time

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
)

from db import get_settings, set_value, auto_reply_stats
from keyboards import back

router = Router()


class AutoReplyForm(StatesGroup):
    message = State()
    schedule = State()
    cooldown = State()
    exceptions = State()
    rules = State()


def cancel_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✖️ Bekor qilish", callback_data="ar:cancel")
    ]])


def auto_reply_menu(row):
    enabled = bool(row.get("auto_reply_enabled"))
    away = bool(row.get("auto_reply_away"))
    mode = row.get("auto_reply_mode", "both")
    mode_label = {
        "always": "Doim faol",
        "manual": "Qo‘lda bandman",
        "schedule": "Jadval bo‘yicha",
        "both": "Ikkalasi ham",
    }.get(mode, "Ikkalasi ham")
    start = row.get("auto_reply_start", "22:00")
    end = row.get("auto_reply_end", "08:00")
    cooldown = row.get("auto_reply_cooldown_hours", 6)

    rows = [
        [InlineKeyboardButton(text="🟢 Yoqilgan" if enabled else "⚪️ O‘chirilgan", callback_data="ar:toggle")],
        [InlineKeyboardButton(text="🔕 Bandman: " + ("🟢" if away else "⚪️"), callback_data="ar:away")],
        [InlineKeyboardButton(text="⚙️ Rejim: " + mode_label, callback_data="ar:mode")],
        [InlineKeyboardButton(text="✏️ Javob matnini o‘zgartirish", callback_data="ar:message")],
        [InlineKeyboardButton(text=f"🕒 Jadval: {start}–{end}", callback_data="ar:schedule")],
        [InlineKeyboardButton(text=f"⏱ Takrorlash: {cooldown} soat", callback_data="ar:cooldown")],
        [InlineKeyboardButton(text="👥 Kontaktlarni chetlab o‘tish: " + ("🟢" if row.get("auto_reply_ignore_contacts") else "⚪️"), callback_data="ar:contacts")],
        [
            InlineKeyboardButton(text="🚫 Istisnolar", callback_data="ar:exceptions"),
            InlineKeyboardButton(text="🔑 Kalit so‘zlar", callback_data="ar:rules"),
        ],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="ar:stats")],
        [InlineKeyboardButton(text="⬅️ Sozlamalar", callback_data="settings")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show(c):
    row = await get_settings(c.from_user.id)
    await c.message.edit_text(
        "🤖 <b>Auto Reply</b>\n\n"
        "Shaxsiy xabarlarga tanlangan holat yoki jadval bo‘yicha avtomatik javob beradi.\n\n"
        f"Holat: {'🟢 Yoqilgan' if row.get('auto_reply_enabled') else '⚪️ O‘chirilgan'}\n"
        f"Rejim: {row.get('auto_reply_mode', 'both')}\n"
        f"Javob matni: <i>{'sozlangan' if row.get('auto_reply_message') else 'standart'}</i>\n\n"
        "Eslatma: Telegram online/offline holatini doimiy va ishonchli aniqlashga ruxsat bermaydi. "
        "Shu sabab bandlik rejimi qo‘lda yoki jadval orqali boshqariladi.",
        reply_markup=auto_reply_menu(row),
    )


@router.callback_query(F.data == "auto_reply")
async def open_auto_reply(c: CallbackQuery):
    row = await get_settings(c.from_user.id)
    if not row.get("session"):
        return await c.answer("Avval Telegram akkauntini ulang.", show_alert=True)
    await show(c)
    await c.answer()


@router.callback_query(F.data.startswith("ar:"))
async def auto_reply_action(c: CallbackQuery, state: FSMContext):
    uid = c.from_user.id
    row = await get_settings(uid)
    action = c.data.split(":", 1)[1]

    if action == "cancel":
        await state.clear()
        await show(c)
        return await c.answer("Sozlash bekor qilindi")

    if action == "toggle":
        await set_value("auto_reply_enabled", not row.get("auto_reply_enabled"), uid)
        await show(c)
        return await c.answer("Auto Reply holati o‘zgartirildi")

    if action == "away":
        await set_value("auto_reply_away", not row.get("auto_reply_away"), uid)
        await show(c)
        return await c.answer("Bandlik holati o‘zgartirildi")

    if action == "contacts":
        await set_value("auto_reply_ignore_contacts", not row.get("auto_reply_ignore_contacts"), uid)
        await show(c)
        return await c.answer("Kontakt sozlamasi saqlandi")

    if action == "mode":
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="♾️ Doim faol", callback_data="arset:always")],
            [InlineKeyboardButton(text="🔕 Qo‘lda bandman", callback_data="arset:manual")],
            [InlineKeyboardButton(text="🕒 Jadval bo‘yicha", callback_data="arset:schedule")],
            [InlineKeyboardButton(text="🔄 Ikkalasi ham", callback_data="arset:both")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="auto_reply")],
        ])
        await c.message.edit_text("Auto Reply rejimini tanlang:", reply_markup=markup)
        return await c.answer()

    if action == "stats":
        stats = await auto_reply_stats(uid)
        await c.message.edit_text(
            f"📊 <b>Auto Reply statistikasi</b>\n\n"
            f"📨 Muvaffaqiyatli yuborilgan javoblar: <b>{stats['total']}</b>\n"
            f"👥 Javob berilgan odamlar: <b>{stats['people']}</b>",
            reply_markup=back("auto_reply"),
        )
        return await c.answer()

    prompts = {
        "message": (
            "✏️ <b>Avtomatik javob matni</b>\n"
            "Yuboriladigan matnni kiriting (1–4000 belgi).\n"
            "Bekor qilish uchun pastdagi tugmani bosing.",
            AutoReplyForm.message,
        ),
        "schedule": (
            "🕒 <b>Javob berish jadvali</b>\n"
            "Masalan: <code>22:00-08:00</code>\n"
            "Jadvalni o‘chirish: <code>off</code>",
            AutoReplyForm.schedule,
        ),
        "cooldown": (
            "⏱ <b>Takrorlash oralig‘i</b>\n"
            "0–168 soat oralig‘ida butun son yuboring.\n"
            "Masalan, 6 — bir odamga 6 soatda ko‘pi bilan bir marta javob.",
            AutoReplyForm.cooldown,
        ),
        "exceptions": (
            "🚫 <b>Istisnolar ro‘yxati</b>\n"
            "Javob yuborilmasin degan Telegram ID yoki @username'larni vergul bilan kiriting.\n"
            "Masalan: <code>123456789, @username</code>\n"
            "Ro‘yxatni tozalash: <code>none</code>",
            AutoReplyForm.exceptions,
        ),
        "rules": (
            "🔑 <b>Kalit so‘zli javoblar</b>\n"
            "Har bir qatorni quyidagi shaklda kiriting:\n"
            "<code>narx => Narxlarimizni keyin yuboraman\n"
            "salom,assalom => Va alaykum assalom!</code>\n"
            "Ko‘pi bilan 20 ta qoida. Tozalash: <code>none</code>",
            AutoReplyForm.rules,
        ),
    }
    if action in prompts:
        prompt, form_state = prompts[action]
        await state.set_state(form_state)
        await c.message.answer(prompt, reply_markup=cancel_keyboard())
        return await c.answer()

    await c.answer("Noma’lum amal", show_alert=True)


@router.callback_query(F.data.startswith("arset:"))
async def set_mode(c: CallbackQuery):
    mode = c.data.split(":", 1)[1]
    if mode not in ("always", "manual", "schedule", "both"):
        return await c.answer("Rejim noto‘g‘ri", show_alert=True)
    await set_value("auto_reply_mode", mode, c.from_user.id)
    await show(c)
    await c.answer("Rejim saqlandi")


@router.message(AutoReplyForm.message)
async def save_message(m: Message, state: FSMContext):
    value = (m.text or "").strip()
    if not value or len(value) > 4000:
        return await m.answer("❌ Javob matni bo‘sh bo‘lmasin va 4000 belgidan oshmasin.", reply_markup=cancel_keyboard())
    await set_value("auto_reply_message", value, m.from_user.id)
    await state.clear()
    await m.answer("✅ Auto Reply matni saqlandi.", reply_markup=back("auto_reply"))


@router.message(AutoReplyForm.schedule)
async def save_schedule(m: Message, state: FSMContext):
    value = (m.text or "").strip()
    if value.casefold() == "off":
        start, end = "00:00", "00:00"
    else:
        try:
            left, right = value.split("-", 1)
            start = time.fromisoformat(left.strip()).strftime("%H:%M")
            end = time.fromisoformat(right.strip()).strftime("%H:%M")
        except ValueError:
            return await m.answer("❌ Format noto‘g‘ri. Masalan: <code>22:00-08:00</code>", reply_markup=cancel_keyboard())
    await set_value("auto_reply_start", start, m.from_user.id)
    await set_value("auto_reply_end", end, m.from_user.id)
    await state.clear()
    await m.answer("✅ Jadval saqlandi.", reply_markup=back("auto_reply"))


@router.message(AutoReplyForm.cooldown)
async def save_cooldown(m: Message, state: FSMContext):
    try:
        hours = int((m.text or "").strip())
        if not 0 <= hours <= 168:
            raise ValueError()
    except ValueError:
        return await m.answer("❌ 0 dan 168 gacha butun son yuboring.", reply_markup=cancel_keyboard())
    await set_value("auto_reply_cooldown_hours", hours, m.from_user.id)
    await state.clear()
    await m.answer("✅ Takrorlash oralig‘i saqlandi.", reply_markup=back("auto_reply"))


@router.message(AutoReplyForm.exceptions)
async def save_exceptions(m: Message, state: FSMContext):
    raw = (m.text or "").strip()
    values = [] if raw.casefold() == "none" else [x.strip().lstrip("@") for x in raw.split(",") if x.strip()]
    if len(values) > 100:
        return await m.answer("❌ Ko‘pi bilan 100 ta istisno kiriting.", reply_markup=cancel_keyboard())
    if any(len(value) > 64 for value in values):
        return await m.answer("❌ ID yoki username juda uzun. Qayta tekshiring.", reply_markup=cancel_keyboard())
    await set_value("auto_reply_exceptions", json.dumps(values, ensure_ascii=False), m.from_user.id)
    await state.clear()
    await m.answer("✅ Istisnolar saqlandi.", reply_markup=back("auto_reply"))


@router.message(AutoReplyForm.rules)
async def save_rules(m: Message, state: FSMContext):
    raw = (m.text or "").strip()
    rules = []
    if raw.casefold() != "none":
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        if len(lines) > 20:
            return await m.answer("❌ Ko‘pi bilan 20 ta qoida kiriting.", reply_markup=cancel_keyboard())
        for line in lines:
            if "=>" not in line:
                return await m.answer("❌ Har bir qator <code>kalit so‘z => javob</code> shaklida bo‘lsin.", reply_markup=cancel_keyboard())
            left, reply = line.split("=>", 1)
            keywords = [x.strip() for x in left.split(",") if x.strip()]
            reply = reply.strip()
            if not keywords or not reply:
                return await m.answer("❌ Kalit so‘z va javob bo‘sh bo‘lmasin.", reply_markup=cancel_keyboard())
            if len(keywords) > 10 or any(len(word) > 64 for word in keywords):
                return await m.answer("❌ Har bir qoida uchun 10 tagacha, 64 belgidan qisqa kalit so‘z kiriting.", reply_markup=cancel_keyboard())
            if len(reply) > 1000:
                return await m.answer("❌ Har bir qoida javobi 1000 belgidan oshmasin.", reply_markup=cancel_keyboard())
            rules.append({"keywords": keywords, "reply": reply})

    await set_value("auto_reply_rules", json.dumps(rules, ensure_ascii=False), m.from_user.id)
    await state.clear()
    await m.answer("✅ Kalit so‘zli javoblar saqlandi.", reply_markup=back("auto_reply"))
