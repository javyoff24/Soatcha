from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from config import MINIAPP_URL


def main_menu(connected=False, admin=False):
    rows = []
    if MINIAPP_URL.startswith("https://"):
        rows.append([InlineKeyboardButton(text="📱 Soatcha Mini App", web_app=WebAppInfo(url=MINIAPP_URL))])
    rows.extend([
        [InlineKeyboardButton(text=("🟢 Akkaunt ulangan" if connected else "🔐 Telegram akkauntini ulash"), callback_data="connect")],
        [InlineKeyboardButton(text="📝 Bio shablonlari", callback_data="bio_templates")],
        [InlineKeyboardButton(text="⚙️ Sozlamalar", callback_data="settings")],
        [InlineKeyboardButton(text="ℹ️ Yordam", callback_data="help")],
    ])
    if admin:
        rows.append([InlineKeyboardButton(text="🛡 Admin panel", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back(target="settings"):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data=target)]])


def settings_menu(u):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🕒 Ismda soat: " + ("🟢" if u["clock_enabled"] else "⚪️"), callback_data="clock")],
        [InlineKeyboardButton(text="🔣 Ajratgich", callback_data="separator"), InlineKeyboardButton(text="🔢 Shrift", callback_data="font")],
        [InlineKeyboardButton(text="🌍 Vaqt mintaqasi", callback_data="timezone")],
        [InlineKeyboardButton(text="📝 Bio sanagich: " + ("🟢" if u["bio_enabled"] else "⚪️"), callback_data="bio")],
        [InlineKeyboardButton(text="🤖 Auto Reply: " + ("🟢" if u.get("auto_reply_enabled") else "⚪️"), callback_data="auto_reply")],
        [InlineKeyboardButton(text="📋 Bio shablonlarini boshqarish", callback_data="bio_templates")],
        [InlineKeyboardButton(text="🔌 Telegram akkauntini uzish", callback_data="logout_confirm")],
        [InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data="home")],
    ])


def choices(items, prefix, selected=None):
    rows = []
    for label, value in items:
        shown = ("✅ " if str(value) == str(selected) else "") + label
        rows.append([InlineKeyboardButton(text=shown, callback_data=f"{prefix}:{value}")])
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="settings")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def bio_templates(items=None):
    rows = [
        [InlineKeyboardButton(text="🌙 Ramazon — avtomatik", callback_data="bioadd:ramadan")],
        [InlineKeyboardButton(text="🎆 Yangi yil — avtomatik", callback_data="bioadd:newyear")],
        [InlineKeyboardButton(text="🎂 Tug‘ilgan kun", callback_data="bioadd:birthday")],
        [InlineKeyboardButton(text="🇺🇿 Mustaqillik kuni", callback_data="bioadd:independence")],
        [InlineKeyboardButton(text="✍️ O‘z shablonim", callback_data="bioadd:custom")],
    ]
    if items:
        rows.append([InlineKeyboardButton(text="📋 Mening sanagichlarim", callback_data="biolist")])
        for index, item in enumerate(items):
            label = (item.get("template") or "Bio shabloni").replace("{days}", "N")
            rows.append([InlineKeyboardButton(text=f"🗑 {label[:35]}", callback_data=f"biodel:{index}")])
    else:
        rows.append([InlineKeyboardButton(text="📋 Mening sanagichlarim", callback_data="biolist")])
    rows.append([InlineKeyboardButton(text="⬅️ Bosh menyu", callback_data="home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
