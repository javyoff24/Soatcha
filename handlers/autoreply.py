import json
from datetime import time
from aiogram import Router, F
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db import get_settings, set_value, auto_reply_stats
from keyboards import back

router = Router()

class AutoReplyForm(StatesGroup):
    message = State()
    schedule = State()
    cooldown = State()
    exceptions = State()
    rules = State()

def auto_reply_menu(row):
    enabled = bool(row.get("auto_reply_enabled"))
    away = bool(row.get("auto_reply_away"))
    mode = row.get("auto_reply_mode", "both")
    mode_label = {"manual":"Qo‘lda bandman", "schedule":"Jadval bo‘yicha", "both":"Ikkalasi ham"}.get(mode, "Ikkalasi ham")
    rows = [
        [InlineKeyboardButton(text="🟢 Yoqilgan" if enabled else "⚪️ O‘chirilgan", callback_data="ar:toggle")],
        [InlineKeyboardButton(text="🔕 Bandman: " + ("🟢" if away else "⚪️"), callback_data="ar:away")],
        [InlineKeyboardButton(text="⚙️ Rejim: " + mode_label, callback_data="ar:mode")],
        [InlineKeyboardButton(text="✏️ Javob matnini o‘zgartirish", callback_data="ar:message")],
        [InlineKeyboardButton(text=f"🕒 Jadval: {row.get('auto_reply_start','22:00')}–{row.get('auto_reply_end','08:00')}", callback_data="ar:schedule")],
        [InlineKeyboardButton(text=f"⏱ Takrorlash: {row.get('auto_reply_cooldown_hours',6)} soat", callback_data="ar:cooldown")],
        [InlineKeyboardButton(text="👥 Kontaktlarni chetlab o‘tish: " + ("🟢" if row.get("auto_reply_ignore_contacts") else "⚪️"), callback_data="ar:contacts")],
        [InlineKeyboardButton(text="🚫 Istisnolar", callback_data="ar:exceptions"), InlineKeyboardButton(text="🔑 Kalit so‘zlar", callback_data="ar:rules")],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="ar:stats")],
        [InlineKeyboardButton(text="⬅️ Sozlamalar", callback_data="settings")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)

async def show(c):
    row = await get_settings(c.from_user.id)
    await c.message.edit_text(
        "🤖 <b>Auto Reply</b>\n\n"
        "Shaxsiy xabarlarga siz belgilagan holat yoki jadvalda avtomatik javob beradi.\n"
        "«Bandman» tugmasi qo‘lda boshqariladi; jadval esa mahalliy vaqt mintaqangizga amal qiladi.\n\n"
        "Eslatma: Telegram akkauntining haqiqiy online/offline holatini doimiy va ishonchli aniqlab bo‘lmaydi. Shu sabab «Bandman» rejimi qo‘lda yoqiladi.",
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
    if action == "toggle":
        await set_value("auto_reply_enabled", not row.get("auto_reply_enabled"), uid)
        await show(c); return await c.answer("Auto Reply holati o‘zgartirildi")
    if action == "away":
        await set_value("auto_reply_away", not row.get("auto_reply_away"), uid)
        await show(c); return await c.answer("Bandman holati o‘zgartirildi")
    if action == "contacts":
        await set_value("auto_reply_ignore_contacts", not row.get("auto_reply_ignore_contacts"), uid)
        await show(c); return await c.answer("Kontakt sozlamasi saqlandi")
    if action == "mode":
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔕 Qo‘lda bandman", callback_data="arset:manual")],
            [InlineKeyboardButton(text="🕒 Jadval bo‘yicha", callback_data="arset:schedule")],
            [InlineKeyboardButton(text="🔄 Ikkalasi ham", callback_data="arset:both")],
            [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="auto_reply")],
        ])
        await c.message.edit_text("Auto Reply rejimini tanlang:", reply_markup=markup)
        return await c.answer()
    prompts = {
        "message": ("Avtomatik javob matnini yuboring:", AutoReplyForm.message),
        "schedule": ("Jadvalni <code>22:00-08:00</code> ko‘rinishida yuboring. O‘chirish uchun <code>off</code> yozing:", AutoReplyForm.schedule),
        "cooldown": ("Bir odamga necha soatda bir javob berilsin? 0–168 oralig‘ida soat kiriting. 0 — har xabarga javob:", AutoReplyForm.cooldown),
        "exceptions": ("Javob yuborilmasin degan Telegram ID yoki @username'larni vergul bilan yuboring. Bo‘sh ro‘yxat uchun <code>none</code>:", AutoReplyForm.exceptions),
        "rules": ("Kalit so‘zli javoblarni har qatorda shunday yuboring:\n<code>narx => Narxlarimizni keyin yuboraman\nsalom,assalom => Va alaykum assalom!</code>\nO‘chirish uchun <code>none</code>:", AutoReplyForm.rules),
    }
    if action == "stats":
        stats = await auto_reply_stats(uid)
        await c.message.edit_text(
            f"📊 <b>Auto Reply statistikasi</b>\n\n📨 Yuborilgan javoblar: <b>{stats['total']}</b>\n👥 Javob berilgan odamlar: <b>{stats['people']}</b>",
            reply_markup=back("auto_reply"),
        )
        return await c.answer()
    if action in prompts:
        prompt, form_state = prompts[action]
        await state.set_state(form_state)
        await c.message.answer(prompt)
        return await c.answer()
    await c.answer("Noma’lum amal", show_alert=True)

@router.callback_query(F.data.startswith("arset:"))
async def set_mode(c: CallbackQuery):
    mode = c.data.split(":", 1)[1]
    if mode not in ("manual", "schedule", "both"):
        return await c.answer("Rejim noto‘g‘ri", show_alert=True)
    await set_value("auto_reply_mode", mode, c.from_user.id)
    await show(c)
    await c.answer("Rejim saqlandi")

@router.message(AutoReplyForm.message)
async def save_message(m: Message, state: FSMContext):
    value = (m.text or "").strip()
    if not value or len(value) > 4000:
        return await m.answer("Javob 1–4000 belgi bo‘lishi kerak.")
    await set_value("auto_reply_message", value, m.from_user.id)
    await state.clear()
    await m.answer("✅ Auto Reply matni saqlandi.", reply_markup=back("auto_reply"))

@router.message(AutoReplyForm.schedule)
async def save_schedule(m: Message, state: FSMContext):
    value = (m.text or "").strip()
    if value.lower() == "off":
        start, end = "00:00", "00:00"
    else:
        try:
            left, right = value.split("-", 1)
            start = time.fromisoformat(left.strip()).strftime("%H:%M")
            end = time.fromisoformat(right.strip()).strftime("%H:%M")
        except ValueError:
            return await m.answer("Format xato. Masalan: 22:00-08:00")
    await set_value("auto_reply_start", start, m.from_user.id)
    await set_value("auto_reply_end", end, m.from_user.id)
    await state.clear()
    await m.answer("✅ Jadval saqlandi.", reply_markup=back("auto_reply"))

@router.message(AutoReplyForm.cooldown)
async def save_cooldown(m: Message, state: FSMContext):
    try:
        hours = int((m.text or "").strip())
        if not 0 <= hours <= 168: raise ValueError()
    except ValueError:
        return await m.answer("0 dan 168 gacha butun son yuboring.")
    await set_value("auto_reply_cooldown_hours", hours, m.from_user.id)
    await state.clear()
    await m.answer("✅ Takrorlash oralig‘i saqlandi.", reply_markup=back("auto_reply"))

@router.message(AutoReplyForm.exceptions)
async def save_exceptions(m: Message, state: FSMContext):
    raw = (m.text or "").strip()
    values = [] if raw.lower() == "none" else [x.strip().lstrip("@") for x in raw.split(",") if x.strip()]
    if len(values) > 100:
        return await m.answer("Ko‘pi bilan 100 ta istisno kiriting.")
    await set_value("auto_reply_exceptions", json.dumps(values, ensure_ascii=False), m.from_user.id)
    await state.clear()
    await m.answer("✅ Istisnolar saqlandi.", reply_markup=back("auto_reply"))

@router.message(AutoReplyForm.rules)
async def save_rules(m: Message, state: FSMContext):
    raw = (m.text or "").strip()
    rules = []
    if raw.lower() != "none":
        for line in raw.splitlines():
            if "=>" not in line:
                return await m.answer("Har bir qator kalit so‘z => javob shaklida bo‘lsin.")
            left, reply = line.split("=>", 1)
            keywords = [x.strip() for x in left.split(",") if x.strip()]
            reply = reply.strip()
            if not keywords or not reply:
                return await m.answer("Kalit so‘z va javob bo‘sh bo‘lmasin.")
            rules.append({"keywords": keywords[:10], "reply": reply[:1000]})
        if len(rules) > 20:
            return await m.answer("Ko‘pi bilan 20 ta qoida kiriting.")
    await set_value("auto_reply_rules", json.dumps(rules, ensure_ascii=False), m.from_user.id)
    await state.clear()
    await m.answer("✅ Kalit so‘zli javoblar saqlandi.", reply_markup=back("auto_reply"))
