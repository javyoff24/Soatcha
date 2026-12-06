import asyncio
import json
import html
from datetime import datetime, time
from zoneinfo import ZoneInfo

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from config import ADMIN_ID
from db import (
    list_users, set_user_banned, log_admin_action, list_admin_logs,
    auto_reply_stats, update_telegram_profile, get_settings, set_value,
)
from fonts import FONTS
from bio_fonts import BIO_FONTS, apply_bio_font
from services.userbot import userbot
from services.bio import refresh_bio

router = Router()


class AdminForm(StatesGroup):
    direct_message = State()
    broadcast = State()
    search = State()
    setting_value = State()


def _allowed(uid):
    return int(uid) == int(ADMIN_ID)


def _users_keyboard(users, page, total_pages):
    rows = []
    for item in users:
        uid = int(item["user_id"])
        status = "🚫" if item.get("admin_banned") else ("🟢" if item.get("connected") else "⚪️")
        name = " ".join(filter(None, [item.get("telegram_first_name"), item.get("telegram_last_name")])).strip()
        username = ("@" + item["telegram_username"]) if item.get("telegram_username") else ""
        label = name or username or item.get("telegram_phone") or f"ID {uid}"
        if username and name:
            label += f" · {username}"
        rows.append([InlineKeyboardButton(
            text=f"{status} {label[:48]}", callback_data=f"adm:user:{uid}:{page}"
        )])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"adm:page:{page-1}"))
    nav.append(InlineKeyboardButton(text=f"{page+1}/{max(1,total_pages)}", callback_data="adm:noop"))
    if page + 1 < total_pages:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"adm:page:{page+1}"))
    rows.append(nav)
    rows.append([InlineKeyboardButton(text="🔎 Qidirish", callback_data="adm:search")])
    rows.append([InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_users(target, page=0):
    users = await list_users()
    page_size = 10
    total_pages = max(1, (len(users) + page_size - 1) // page_size)
    page = max(0, min(int(page), total_pages - 1))
    chunk = users[page * page_size:(page + 1) * page_size]
    connected = sum(bool(x.get("connected")) for x in users)
    banned = sum(bool(x.get("admin_banned")) for x in users)
    text = (
        "👥 <b>Ulangan foydalanuvchilar</b>\n\n"
        f"Jami: <b>{len(users)}</b> · Ulangan: <b>{connected}</b> · Ban: <b>{banned}</b>\n"
        f"Har sahifada 10 ta foydalanuvchi.\n\n"
        + ("\n".join(
            f"{'🚫' if x.get('admin_banned') else ('🟢' if x.get('connected') else '⚪️')} "
            f"<code>{x['user_id']}</code>"
            for x in chunk
        ) or "Hozircha foydalanuvchilar yo‘q.")
    )
    markup = _users_keyboard(chunk, page, total_pages)
    if isinstance(target, Message):
        await target.answer(text, reply_markup=markup)
    else:
        await target.message.edit_text(text, reply_markup=markup)


@router.message(Command("adminusers"))
async def admin_users_command(m: Message):
    if not _allowed(m.from_user.id):
        return
    await show_users(m, 0)


@router.callback_query(F.data == "admin_users")
async def admin_users_callback(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    await show_users(c, 0)
    await c.answer()


@router.callback_query(F.data.startswith("adm:page:"))
async def admin_page(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    await show_users(c, int(c.data.rsplit(":", 1)[1]))
    await c.answer()


@router.callback_query(F.data.startswith("adm:user:"))
async def admin_user_detail(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, uid, page = c.data.split(":")
    uid, page = int(uid), int(page)
    users = await list_users()
    user = next((x for x in users if int(x["user_id"]) == uid), None)
    if not user:
        return await c.answer("Foydalanuvchi topilmadi", show_alert=True)
    status = "Ban qilingan" if user.get("admin_banned") else ("Akkaunt ulangan" if user.get("connected") else "Akkaunt ulanmagan")
    display_name = " ".join(filter(None, [user.get("telegram_first_name"), user.get("telegram_last_name")])) or "Ko‘rsatilmagan"
    username = "@" + user["telegram_username"] if user.get("telegram_username") else "Yo‘q"
    phone = user.get("telegram_phone") or "Telegram orqali berilmagan"
    text = (
        "👤 <b>Foydalanuvchi</b>\n\n"
        f"Ismi: <b>{display_name}</b>\nUsername: <b>{username}</b>\nTelefon: <b>{phone}</b>\n"
        f"Telegram ID: <code>{uid}</code>\n"
        f"Holati: <b>{status}</b>\n"
        f"Soat: {'🟢' if user.get('clock_enabled') else '⚪️'}\n"
        f"Bio: {'🟢' if user.get('bio_enabled') else '⚪️'}\n"
        f"Ro‘yxatdan o‘tgan: {user.get('created_at')}"
    )
    ban_label = "♻️ Ban’dan chiqarish" if user.get("admin_banned") else "🚫 Ban qilish"
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛠 Sozlamalarni boshqarish", callback_data=f"adm:settings:{uid}:{page}")],
        [InlineKeyboardButton(text=ban_label, callback_data=f"adm:ban:{uid}:{page}")],
        [InlineKeyboardButton(text="✉️ Shaxsiy xabar", callback_data=f"adm:dm:{uid}")],
        [InlineKeyboardButton(text="⬅️ Foydalanuvchilar", callback_data=f"adm:page:{page}")],
    ])
    await c.message.edit_text(text, reply_markup=markup)
    await c.answer()


@router.callback_query(F.data.startswith("adm:ban:"))
async def admin_toggle_ban(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, raw_page = c.data.split(":")
    uid, page = int(raw_uid), int(raw_page)
    users = await list_users()
    user = next((x for x in users if int(x["user_id"]) == uid), None)
    if not user:
        return await c.answer("Foydalanuvchi topilmadi", show_alert=True)
    banned = not bool(user.get("admin_banned"))
    await set_user_banned(uid, banned)
    await log_admin_action(c.from_user.id, "ban" if banned else "unban", uid)
    await c.answer("Foydalanuvchi ban qilindi" if banned else "Ban bekor qilindi", show_alert=True)
    await show_users(c, page)


@router.callback_query(F.data.startswith("adm:dm:"))
async def admin_dm_start(c: CallbackQuery, state: FSMContext):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    uid = int(c.data.rsplit(":", 1)[1])
    await state.set_state(AdminForm.direct_message)
    await state.update_data(target_id=uid)
    await c.message.answer(f"Foydalanuvchi <code>{uid}</code> ga yuboriladigan xabarni kiriting.")
    await c.answer()


@router.message(AdminForm.direct_message)
async def admin_dm_send(m: Message, state: FSMContext):
    if not _allowed(m.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    uid = int(data["target_id"])
    try:
        await m.bot.copy_message(uid, m.chat.id, m.message_id)
        await log_admin_action(m.from_user.id, "direct_message", uid)
        await m.answer("✅ Xabar yuborildi.")
    except Exception as exc:
        await m.answer(f"❌ Xabar yuborilmadi: {type(exc).__name__}")
    await state.clear()


@router.callback_query(F.data == "adm:broadcast")
async def admin_broadcast_start(c: CallbackQuery, state: FSMContext):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    await state.set_state(AdminForm.broadcast)
    await c.message.answer("Barcha ro‘yxatdan o‘tgan foydalanuvchilarga yuboriladigan xabarni kiriting. Bekor qilish: /cancel")
    await c.answer()


@router.message(AdminForm.broadcast, Command("cancel"))
async def admin_broadcast_cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Broadcast bekor qilindi.")


@router.message(AdminForm.broadcast)
async def admin_broadcast_send(m: Message, state: FSMContext):
    if not _allowed(m.from_user.id):
        await state.clear()
        return
    users = await list_users()
    sent = failed = 0
    for item in users:
        uid = int(item["user_id"])
        if item.get("admin_banned"):
            continue
        try:
            await m.bot.copy_message(uid, m.chat.id, m.message_id)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.06)
    await log_admin_action(m.from_user.id, "broadcast", details=f"sent={sent}; failed={failed}")
    await state.clear()
    await m.answer(f"📢 Broadcast yakunlandi.\n✅ Yuborildi: {sent}\n⚠️ Yuborilmadi: {failed}")


@router.callback_query(F.data == "adm:search")
async def admin_search_start(c: CallbackQuery, state: FSMContext):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    await state.set_state(AdminForm.search)
    await c.message.answer("Telegram ID bo‘yicha qidirish uchun raqam yuboring.")
    await c.answer()


@router.message(AdminForm.search)
async def admin_search(m: Message, state: FSMContext):
    if not _allowed(m.from_user.id):
        await state.clear()
        return
    try:
        uid = int((m.text or "").strip())
    except ValueError:
        return await m.answer("Faqat Telegram ID raqamini yuboring.")
    users = await list_users()
    user = next((x for x in users if int(x["user_id"]) == uid), None)
    await state.clear()
    if not user:
        return await m.answer("Foydalanuvchi topilmadi.")
    status = "🚫 Ban" if user.get("admin_banned") else ("🟢 Ulangan" if user.get("connected") else "⚪️ Ulanmagan")
    await m.answer(
        f"👤 <b>{uid}</b>\nHolat: {status}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Profilni ochish", callback_data=f"adm:user:{uid}:0")]
        ])
    )


@router.callback_query(F.data == "adm:logs")
async def admin_logs(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    rows = await list_admin_logs(20)
    lines = [
        f"• {x['created_at']:%Y-%m-%d %H:%M} — {x['action']} — "
        f"{x['target_id'] or '—'} {x['details']}"
        for x in rows
    ]
    await c.message.edit_text("📜 <b>Admin loglari</b>\n\n" + ("\n".join(lines) or "Hozircha log yo‘q."),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin")]
        ]))
    await c.answer()


@router.callback_query(F.data == "adm:stats")
async def admin_stats(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    users = await list_users()
    connected = sum(bool(x.get("connected")) for x in users)
    banned = sum(bool(x.get("admin_banned")) for x in users)
    clocks = sum(bool(x.get("clock_enabled")) for x in users)
    bios = sum(bool(x.get("bio_enabled")) for x in users)
    await c.message.edit_text(
        "📊 <b>Soatcha statistikasi</b>\n\n"
        f"Jami user: <b>{len(users)}</b>\nUlangan akkaunt: <b>{connected}</b>\n"
        f"Ban: <b>{banned}</b>\nFaol soat: <b>{clocks}</b>\nFaol bio: <b>{bios}</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin")]
        ])
    )
    await c.answer()


@router.callback_query(F.data == "adm:noop")
async def admin_noop(c: CallbackQuery):
    await c.answer()


# ---------------------------------------------------------------------------
# Admin user settings editor. Every callback and message handler checks the
# configured admin ID; target IDs are taken only from the signed admin UI.
# ---------------------------------------------------------------------------

_ADMIN_EDIT_FIELDS = {
    "first_name": ("Asosiy ism", "Telegram profilidagi ismning asosiy qismi."),
    "last_name": ("Familiya", "Telegram profilidagi familiya."),
    "bio_text": ("Qo‘lda bio", "70 belgigacha bo‘lgan bio matnini yuboring."),
    "auto_reply_message": ("Auto Reply matni", "1–4000 belgilik avtomatik javob matnini yuboring."),
    "auto_reply_schedule": ("Auto Reply jadvali", "HH:MM-HH:MM shaklida yuboring (masalan 22:00-08:00), o‘chirish uchun off."),
    "auto_reply_cooldown_hours": ("Javob oralig‘i", "0–168 oralig‘ida soat sonini yuboring."),
    "auto_reply_exceptions": ("Auto Reply istisnolari", "Telegram ID yoki @username'larni vergul bilan yuboring. Tozalash: none."),
    "auto_reply_rules": ("Kalit so‘z qoidalari", "Har qator: kalit1,kalit2 => javob. Tozalash: none."),
}


def _admin_settings_keyboard(uid, row, page):
    yes = lambda key: "🟢" if row.get(key) else "⚪️"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🕒 Soat: {yes('clock_enabled')}", callback_data=f"adm:toggle:{uid}:clock_enabled")],
        [InlineKeyboardButton(text=f"🔢 Soat shrift: {FONTS.get(row.get('font_name'), FONTS['plain'])[0]}", callback_data=f"adm:pick:{uid}:font_name"),
         InlineKeyboardButton(text=f"Ajratgich: {row.get('separator') or '|'}", callback_data=f"adm:pick:{uid}:separator")],
        [InlineKeyboardButton(text=f"🌍 Mintaqa: {row.get('timezone') or 'Asia/Tashkent'}", callback_data=f"adm:pick:{uid}:timezone")],
        [InlineKeyboardButton(text=f"📝 Bio sanagich: {yes('bio_enabled')}", callback_data=f"adm:toggle:{uid}:bio_enabled")],
        [InlineKeyboardButton(text=f"🔤 Bio shrift: {BIO_FONTS.get(row.get('bio_font'), 'Oddiy')}", callback_data=f"adm:pick:{uid}:bio_font"),
         InlineKeyboardButton(text="✏️ Bio matni", callback_data=f"adm:edit:{uid}:bio_text")],
        [InlineKeyboardButton(text="📋 Bio shablonlari", callback_data=f"adm:templates:{uid}")],
        [InlineKeyboardButton(text=f"🤖 Auto Reply: {yes('auto_reply_enabled')}", callback_data=f"adm:toggle:{uid}:auto_reply_enabled")],
        [InlineKeyboardButton(text=f"🔕 Bandman: {yes('auto_reply_away')}", callback_data=f"adm:toggle:{uid}:auto_reply_away"),
         InlineKeyboardButton(text=f"Rejim: {row.get('auto_reply_mode', 'both')}", callback_data=f"adm:pick:{uid}:auto_reply_mode")],
        [InlineKeyboardButton(text="💬 Javob matni", callback_data=f"adm:edit:{uid}:auto_reply_message"),
         InlineKeyboardButton(text="🕒 Jadval", callback_data=f"adm:edit:{uid}:auto_reply_schedule")],
        [InlineKeyboardButton(text=f"⏱ Takrorlash: {row.get('auto_reply_cooldown_hours', 6)} soat", callback_data=f"adm:edit:{uid}:auto_reply_cooldown_hours")],
        [InlineKeyboardButton(text=f"👥 Kontaktlarni chetlash: {yes('auto_reply_ignore_contacts')}", callback_data=f"adm:toggle:{uid}:auto_reply_ignore_contacts")],
        [InlineKeyboardButton(text="🚫 Istisnolar", callback_data=f"adm:edit:{uid}:auto_reply_exceptions"),
         InlineKeyboardButton(text="🔑 Kalit so‘zlar", callback_data=f"adm:edit:{uid}:auto_reply_rules")],
        [InlineKeyboardButton(text="👤 Asosiy ism", callback_data=f"adm:edit:{uid}:first_name"),
         InlineKeyboardButton(text="Familiya", callback_data=f"adm:edit:{uid}:last_name")],
        [InlineKeyboardButton(text="⬅️ Foydalanuvchi profili", callback_data=f"adm:user:{uid}:{page}")],
    ])


async def _show_admin_settings(c, uid, page=0):
    row = await get_settings(uid)
    users = await list_users()
    user = next((item for item in users if int(item["user_id"]) == int(uid)), None)
    if not user:
        return await c.answer("Foydalanuvchi topilmadi", show_alert=True)
    name = " ".join(filter(None, [user.get("telegram_first_name"), user.get("telegram_last_name")])) or str(uid)
    connected = bool(user.get("connected"))
    text = (
        f"🛠 <b>{name}</b> sozlamalari\n"
        f"ID: <code>{uid}</code> · Akkaunt: {'🟢 ulangan' if connected else '⚪️ ulanmagan'}\n\n"
        "Kerakli sozlamani tanlang. O‘zgarishlar foydalanuvchining bazasiga saqlanadi; "
        "Telegram profiliga tegishli o‘zgarishlar ulangan akkauntga ham qo‘llanadi."
    )
    await c.message.edit_text(text, reply_markup=_admin_settings_keyboard(uid, row, page))


@router.callback_query(F.data.startswith("adm:settings:"))
async def admin_settings_open(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, uid, page = c.data.split(":")
    await _show_admin_settings(c, int(uid), int(page))
    await c.answer()


@router.callback_query(F.data.startswith("adm:toggle:"))
async def admin_setting_toggle(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, key = c.data.split(":")
    uid = int(raw_uid)
    row = await get_settings(uid)
    if key not in ("clock_enabled", "bio_enabled", "auto_reply_enabled", "auto_reply_away", "auto_reply_ignore_contacts"):
        return await c.answer("Bu sozlamani almashtirib bo‘lmaydi", show_alert=True)
    enabled = not bool(row.get(key))
    if key in ("clock_enabled", "bio_enabled", "auto_reply_enabled") and enabled and not row.get("session"):
        return await c.answer("Foydalanuvchining Telegram akkaunti ulanmagan", show_alert=True)

    if key == "clock_enabled":
        if enabled:
            await set_value(key, True, uid)
            ok = await userbot.update_clock(uid, datetime.now(ZoneInfo(row.get("timezone") or "Asia/Tashkent")).strftime("%H:%M"))
            if not ok:
                await set_value(key, False, uid)
                return await c.answer("Soatni Telegram profiliga qo‘llab bo‘lmadi", show_alert=True)
        else:
            ok = await userbot.update_profile(uid, first_name=row.get("first_name") or "", last_name=row.get("last_name") or "")
            if not ok:
                return await c.answer("Ismni tiklab bo‘lmadi; soat o‘chirilmagan", show_alert=True)
            await set_value(key, False, uid)
    elif key == "bio_enabled":
        if enabled:
            templates = json.loads(row.get("bio_templates") or "[]")
            if not templates:
                return await c.answer("Avval kamida bitta bio shabloni qo‘shing", show_alert=True)
            await set_value(key, True, uid)
            if not await refresh_bio(uid):
                await set_value(key, False, uid)
                return await c.answer("Bio Telegram profiliga qo‘llanmadi", show_alert=True)
        else:
            if not await userbot.update_profile(uid, about=row.get("original_bio") or ""):
                return await c.answer("Asl bio tiklanmadi; sanagich o‘chirilmagan", show_alert=True)
            await set_value(key, False, uid)
    else:
        await set_value(key, enabled, uid)

    await log_admin_action(c.from_user.id, "setting_toggle", uid, f"{key}={enabled}")
    await _show_admin_settings(c, uid)
    await c.answer("Sozlama yangilandi")


@router.callback_query(F.data.startswith("adm:pick:"))
async def admin_setting_pick(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, key = c.data.split(":")
    uid = int(raw_uid)
    row = await get_settings(uid)
    if key == "font_name":
        choices = [(f"{value[0]} · {value[1]}", name) for name, value in FONTS.items()]
    elif key == "bio_font":
        choices = [(label, name) for name, label in BIO_FONTS.items()]
    elif key == "separator":
        choices = [(value, value) for value in ("|", "•", "—", "⏰")]
    elif key == "timezone":
        choices = [
            ("🇺🇿 Toshkent", "Asia/Tashkent"), ("🇰🇿 Olmaota", "Asia/Almaty"),
            ("🇹🇷 Istanbul", "Europe/Istanbul"), ("🇷🇺 Moskva", "Europe/Moscow"),
            ("🇦🇪 Dubay", "Asia/Dubai"), ("🇬🇧 London", "Europe/London"),
            ("🇺🇸 Nyu-York", "America/New_York"), ("🇺🇸 Los-Anjeles", "America/Los_Angeles"),
        ]
    elif key == "auto_reply_mode":
        choices = [("Doim faol", "always"), ("Qo‘lda bandman", "manual"), ("Jadval", "schedule"), ("Ikkalasi", "both")]
    else:
        return await c.answer("Noma’lum sozlama", show_alert=True)
    rows = [
        [InlineKeyboardButton(text=("✅ " if str(value) == str(row.get(key)) else "") + label[:55],
                              callback_data=f"adm:pickset:{uid}:{key}:{value}")]
        for label, value in choices
    ]
    rows.append([InlineKeyboardButton(text="⬅️ Sozlamalar", callback_data=f"adm:settings:{uid}:0")])
    await c.message.edit_text("Kerakli qiymatni tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await c.answer()


async def _apply_admin_setting(uid, key, value):
    row = await get_settings(uid)
    if key == "bio_text" and row.get("bio_enabled"):
        return False, "Avval bio sanagichini o‘chiring yoki shablonlarni tahrirlang."
    if key in ("bio_text", "first_name", "last_name") and not row.get("session"):
        return False, "Foydalanuvchining Telegram akkaunti ulanmagan."

    await set_value(key, value, uid)
    ok = True
    if key in ("font_name", "separator", "timezone", "first_name", "last_name") and row.get("clock_enabled"):
        zone = value if key == "timezone" else row.get("timezone") or "Asia/Tashkent"
        now_text = datetime.now(ZoneInfo(zone)).strftime("%H:%M")
        ok = await userbot.update_clock(uid, now_text)
    elif key in ("first_name", "last_name"):
        fresh = await get_settings(uid)
        ok = await userbot.update_profile(uid, first_name=fresh.get("first_name") or "", last_name=fresh.get("last_name") or "")
    elif key == "bio_text":
        ok = await userbot.update_profile(uid, about=apply_bio_font(value, row.get("bio_font") or "plain")[:70])
    elif key in ("bio_font", "bio_templates"):
        fresh = await get_settings(uid)
        if fresh.get("bio_enabled"):
            ok = await refresh_bio(uid)
        elif fresh.get("bio_text"):
            ok = await userbot.update_profile(uid, about=apply_bio_font(fresh["bio_text"], fresh.get("bio_font") or "plain")[:70])

    if ok and key == "timezone" and row.get("bio_enabled"):
        ok = await refresh_bio(uid)

    if not ok:
        await set_value(key, row.get(key), uid)
        return False, "Telegram profiliga qo‘llab bo‘lmadi. Eski sozlama tiklandi."
    await log_admin_action(ADMIN_ID, "setting_update", uid, key)
    return True, "Saqlandi va qo‘llandi."


@router.callback_query(F.data.startswith("adm:pickset:"))
async def admin_setting_pick_save(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, key, value = c.data.split(":", 4)
    uid = int(raw_uid)
    if key not in ("font_name", "bio_font", "separator", "timezone", "auto_reply_mode"):
        return await c.answer("Noto‘g‘ri sozlama", show_alert=True)
    if key == "font_name" and value not in FONTS:
        return await c.answer("Shrift topilmadi", show_alert=True)
    if key == "bio_font" and value not in BIO_FONTS:
        return await c.answer("Bio shrifti topilmadi", show_alert=True)
    if key == "separator" and value not in ("|", "•", "—", "⏰"):
        return await c.answer("Ajratgich noto‘g‘ri", show_alert=True)
    if key == "auto_reply_mode" and value not in ("always", "manual", "schedule", "both"):
        return await c.answer("Rejim noto‘g‘ri", show_alert=True)
    if key == "timezone":
        try:
            ZoneInfo(value)
        except Exception:
            return await c.answer("Vaqt mintaqasi noto‘g‘ri", show_alert=True)
    ok, note = await _apply_admin_setting(uid, key, value)
    if not ok:
        return await c.answer(note, show_alert=True)
    await _show_admin_settings(c, uid)
    await c.answer(note)


@router.callback_query(F.data.startswith("adm:edit:"))
async def admin_setting_edit(c: CallbackQuery, state: FSMContext):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, key = c.data.split(":")
    if key not in _ADMIN_EDIT_FIELDS:
        return await c.answer("Bu maydonni tahrirlab bo‘lmaydi", show_alert=True)
    uid = int(raw_uid)
    label, prompt = _ADMIN_EDIT_FIELDS[key]
    await state.set_state(AdminForm.setting_value)
    await state.update_data(target_id=uid, setting_key=key)
    await c.message.answer(
        f"✏️ <b>{label}</b> · <code>{uid}</code>\n{prompt}\nBekor qilish: /cancel",
    )
    await c.answer()


async def _show_admin_templates(c, uid):
    row = await get_settings(uid)
    items = json.loads(row.get("bio_templates") or "[]")
    rows = [
        [
            InlineKeyboardButton(text=f"✏️ {str(item.get('template') or 'Shablon').replace('{days}', 'N')[:28]}",
                                 callback_data=f"adm:templateedit:{uid}:{index}"),
            InlineKeyboardButton(text="🗑", callback_data=f"adm:templatedel:{uid}:{index}"),
        ]
        for index, item in enumerate(items)
    ]
    if len(items) < 5:
        rows.append([InlineKeyboardButton(text="➕ Maxsus shablon qo‘shish", callback_data=f"adm:templateadd:{uid}")])
    rows.append([InlineKeyboardButton(text="⬅️ Sozlamalar", callback_data=f"adm:settings:{uid}:0")])
    summary = "\\n".join(f"{i+1}. {item.get('template', '')}" for i, item in enumerate(items))
    await c.message.edit_text(
        f"📋 <b>Bio shablonlari</b> · <code>{uid}</code>\\n\\n{summary or 'Hozircha shablon yo‘q.'}\\n\\n"
        "Yangi shablon: <code>Matn {days} | YYYY-MM-DD</code>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


@router.callback_query(F.data.startswith("adm:templates:"))
async def admin_templates(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    uid = int(c.data.rsplit(":", 1)[1])
    await _show_admin_templates(c, uid)
    await c.answer()


@router.callback_query(F.data.startswith("adm:templateadd:"))
async def admin_template_add_start(c: CallbackQuery, state: FSMContext):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    uid = int(c.data.rsplit(":", 1)[1])
    row = await get_settings(uid)
    if not row.get("session"):
        return await c.answer("Telegram akkaunt ulanmagan", show_alert=True)
    items = json.loads(row.get("bio_templates") or "[]")
    if len(items) >= 5:
        return await c.answer("Ko‘pi bilan 5 ta shablon", show_alert=True)
    await state.set_state(AdminForm.setting_value)
    await state.update_data(target_id=uid, setting_key="bio_template_add")
    await c.message.answer(
        f"Yangi shablon JSON yuboring · <code>{uid}</code>\\n"
        "<code>{&quot;type&quot;:&quot;birthday&quot;,&quot;month&quot;:5,&quot;day&quot;:10,&quot;template&quot;:&quot;🎂 Tug‘ilgan kunimgacha {days} kun&quot;}</code>\\n"
        "<code>{&quot;type&quot;:&quot;newyear&quot;,&quot;template&quot;:&quot;🎆 Yangi yilgacha {days} kun&quot;}</code>\\n"
        "Turlar: fixed, birthday, annual, newyear, ramadan. Matnda {days} bo‘lishi kerak. Bekor qilish: /cancel"
    )
    await c.answer()


@router.callback_query(F.data.startswith("adm:templateedit:"))
async def admin_template_edit_start(c: CallbackQuery, state: FSMContext):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, raw_index = c.data.split(":")
    uid, index = int(raw_uid), int(raw_index)
    row = await get_settings(uid)
    items = json.loads(row.get("bio_templates") or "[]")
    if index < 0 or index >= len(items):
        return await c.answer("Shablon topilmadi", show_alert=True)
    item = items[index]
    await state.set_state(AdminForm.setting_value)
    await state.update_data(target_id=uid, setting_key="bio_template_edit", template_index=index)
    current_json = html.escape(json.dumps(item, ensure_ascii=False))
    await c.message.answer(
        f"Shablonni tahrirlash · <code>{uid}</code>\\n"
        f"Hozirgi JSON: <code>{current_json}</code>\\n"
        "Yangi qiymatni JSON ko‘rinishida yuboring. Misol: "
        "<code>{&quot;type&quot;:&quot;birthday&quot;,&quot;month&quot;:5,&quot;day&quot;:10,&quot;template&quot;:&quot;🎂 Tug‘ilgan kunimgacha {days} kun&quot;}</code>\\n"
        "Bekor qilish: /cancel"
    )
    await c.answer()


@router.callback_query(F.data.startswith("adm:templatedel:"))
async def admin_template_delete(c: CallbackQuery):
    if not _allowed(c.from_user.id):
        return await c.answer("Ruxsat yo‘q", show_alert=True)
    _, _, raw_uid, raw_index = c.data.split(":")
    uid, index = int(raw_uid), int(raw_index)
    row = await get_settings(uid)
    items = json.loads(row.get("bio_templates") or "[]")
    if index < 0 or index >= len(items):
        return await c.answer("Shablon topilmadi", show_alert=True)
    remaining = items[:index] + items[index + 1:]
    if not remaining and row.get("bio_enabled"):
        if not await userbot.update_profile(uid, about=row.get("original_bio") or ""):
            return await c.answer("Asl bio tiklanmadi; shablon o‘chirilmagan", show_alert=True)
        await set_value("bio_enabled", False, uid)
    await set_value("bio_templates", json.dumps(remaining, ensure_ascii=False), uid)
    if remaining and row.get("bio_enabled") and not await refresh_bio(uid):
        await set_value("bio_templates", json.dumps(items, ensure_ascii=False), uid)
        return await c.answer("Bio yangilanmadi; eski shablonlar tiklandi", show_alert=True)
    await log_admin_action(c.from_user.id, "bio_template_delete", uid, f"index={index}")
    await _show_admin_templates(c, uid)
    await c.answer("Shablon o‘chirildi")


@router.message(AdminForm.setting_value, Command("cancel"))
async def admin_setting_cancel(m: Message, state: FSMContext):
    if not _allowed(m.from_user.id):
        await state.clear()
        return
    await state.clear()
    await m.answer("Tahrirlash bekor qilindi.")


@router.message(AdminForm.setting_value)
async def admin_setting_save(m: Message, state: FSMContext):
    if not _allowed(m.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    uid = int(data["target_id"])
    key = data["setting_key"]
    raw = (m.text or "").strip()
    if not raw:
        return await m.answer("Qiymat bo‘sh bo‘lmasin. Qayta yuboring yoki /cancel bosing.")
    try:
        if key in ("bio_template_add", "bio_template_edit"):
            row = await get_settings(uid)
            items = json.loads(row.get("bio_templates") or "[]")
            if raw.startswith("{"):
                item = json.loads(raw)
                if not isinstance(item, dict):
                    raise ValueError("Shablon JSON obyekt bo‘lishi kerak.")
                kind = item.get("type")
                if kind not in ("fixed", "birthday", "annual", "newyear", "ramadan"):
                    raise ValueError("Shablon turi fixed, birthday, annual, newyear yoki ramadan bo‘lishi kerak.")
                template = str(item.get("template") or "").strip()
                if not template or "{days}" not in template or len(template) > 70:
                    raise ValueError("Shablon matnida {days} bo‘lishi va 70 belgidan oshmasligi kerak.")
                item["template"] = template
                if kind == "fixed":
                    target = datetime.strptime(str(item.get("date") or ""), "%Y-%m-%d").date()
                    if target <= datetime.now(ZoneInfo(row.get("timezone") or "Asia/Tashkent")).date():
                        raise ValueError("fixed shablon sanasi kelajakda bo‘lishi kerak.")
                    item = {"type": "fixed", "date": target.isoformat(), "template": template}
                elif kind in ("birthday", "annual"):
                    month, day = int(item.get("month")), int(item.get("day"))
                    datetime(2000, month, day)
                    item = {"type": kind, "month": month, "day": day, "template": template}
                else:
                    item = {"type": kind, "template": template}
            else:
                template, target = [part.strip() for part in raw.rsplit("|", 1)]
                date_value = datetime.strptime(target, "%Y-%m-%d").date()
                if "{days}" not in template or len(template) > 70:
                    raise ValueError("Shablonda {days} bo‘lishi va 70 belgidan oshmasligi kerak.")
                if date_value <= datetime.now(ZoneInfo(row.get("timezone") or "Asia/Tashkent")).date():
                    raise ValueError("Kelajakdagi sanani kiriting.")
                item = {"type": "fixed", "template": template, "date": date_value.isoformat()}
            if key == "bio_template_add":
                if len(items) >= 5:
                    raise ValueError("Ko‘pi bilan 5 ta shablon qo‘shish mumkin.")
                items.append(item)
            else:
                index = int(data.get("template_index", -1))
                if index < 0 or index >= len(items):
                    raise ValueError("Tahrirlanadigan shablon topilmadi.")
                items[index] = item
            await set_value("bio_templates", json.dumps(items, ensure_ascii=False), uid)
            await set_value("bio_enabled", True, uid)
            if not await refresh_bio(uid):
                await set_value("bio_templates", row.get("bio_templates") or "[]", uid)
                await set_value("bio_enabled", bool(row.get("bio_enabled")), uid)
                raise ValueError("Bio Telegram’ga yangilanmadi; eski sozlamalar tiklandi.")
            action = "bio_template_add" if key == "bio_template_add" else "bio_template_edit"
            await log_admin_action(m.from_user.id, action, uid, item.get("type", "") + ":" + template[:90])
            await state.clear()
            return await m.answer("✅ Bio shabloni saqlandi.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📋 Shablonlarni ko‘rish", callback_data=f"adm:templates:{uid}")],
                [InlineKeyboardButton(text="🛠 Sozlamalar", callback_data=f"adm:settings:{uid}:0")],
            ]))
        elif key == "bio_text":
            if len(raw) > 70:
                raise ValueError("Bio 70 belgidan oshmasligi kerak.")
            value = raw
        elif key in ("first_name", "last_name"):
            if len(raw) > 64:
                raise ValueError("Ism/familiya 64 belgidan oshmasligi kerak.")
            value = raw
        elif key == "auto_reply_message":
            if len(raw) > 4000:
                raise ValueError("Auto Reply matni 4000 belgidan oshmasligi kerak.")
            value = raw
        elif key == "auto_reply_schedule":
            if raw.casefold() == "off":
                start, end = "00:00", "00:00"
            else:
                left, right = raw.split("-", 1)
                start = time.fromisoformat(left.strip()).strftime("%H:%M")
                end = time.fromisoformat(right.strip()).strftime("%H:%M")
            await set_value("auto_reply_start", start, uid)
            await set_value("auto_reply_end", end, uid)
            await log_admin_action(m.from_user.id, "setting_update", uid, "auto_reply_schedule")
            await state.clear()
            return await m.answer("✅ Auto Reply jadvali saqlandi.")
        elif key == "auto_reply_cooldown_hours":
            value = int(raw)
            if not 0 <= value <= 168:
                raise ValueError("0–168 oralig‘ida soat kiriting.")
        elif key == "auto_reply_exceptions":
            values = [] if raw.casefold() == "none" else [part.strip().lstrip("@") for part in raw.split(",") if part.strip()]
            if len(values) > 100 or any(len(item) > 64 for item in values):
                raise ValueError("100 tagacha ID yoki username kiriting; har biri 64 belgidan oshmasin.")
            value = json.dumps(list(dict.fromkeys(values)), ensure_ascii=False)
            key = "auto_reply_exceptions"
        elif key == "auto_reply_rules":
            rules = []
            if raw.casefold() != "none":
                lines = [line.strip() for line in raw.splitlines() if line.strip()]
                if len(lines) > 20:
                    raise ValueError("Ko‘pi bilan 20 ta qoida.")
                for line in lines:
                    if "=>" not in line:
                        raise ValueError("Har qator: kalit1,kalit2 => javob")
                    keywords, reply = [part.strip() for part in line.split("=>", 1)]
                    keys = [part.strip() for part in keywords.split(",") if part.strip()]
                    if not keys or not reply or len(reply) > 1000:
                        raise ValueError("Kalit so‘z va javobni to‘liq kiriting.")
                    rules.append({"keywords": keys, "reply": reply})
            value = json.dumps(rules, ensure_ascii=False)
        else:
            raise ValueError("Noma’lum sozlama.")
        ok, note = await _apply_admin_setting(uid, key, value)
        if not ok:
            return await m.answer("❌ " + note + " Qayta urinib ko‘ring yoki /cancel bosing.")
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        return await m.answer("❌ " + str(exc) + "\nQayta yuboring yoki /cancel bosing.")
    await state.clear()
    await m.answer(
        f"✅ <code>{uid}</code> foydalanuvchi sozlamasi saqlandi.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛠 Sozlamalar", callback_data=f"adm:settings:{uid}:0")],
            [InlineKeyboardButton(text="👤 Profil", callback_data=f"adm:user:{uid}:0")],
        ]),
    )
