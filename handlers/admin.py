import asyncio
from datetime import datetime

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from config import ADMIN_ID
from db import (
    list_users, set_user_banned, log_admin_action, list_admin_logs,
    auto_reply_stats, update_telegram_profile,
)

router = Router()


class AdminForm(StatesGroup):
    direct_message = State()
    broadcast = State()
    search = State()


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
