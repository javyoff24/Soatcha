import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from db import ensure_user
from api_keys import create_api_key, list_api_keys, revoke_api_key

router = Router()
log = logging.getLogger(__name__)


def _private(message):
    return message.chat.type == "private"


def _keys_markup(keys):
    rows = []
    for key in keys:
        rows.append([InlineKeyboardButton(
            text=f"Bekor qilish · {key['name'][:24]} ({key['key_prefix']}…)",
            callback_data=f"apikey:revoke:{key['id']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


@router.message(Command("apikey"))
async def create_key(message: Message):
    if not _private(message):
        return await message.reply("Xavfsizlik uchun /apikey buyrug‘ini bot bilan shaxsiy chatda yuboring.")
    uid = message.from_user.id
    try:
        await ensure_user(uid)
        keys = await list_api_keys(uid)
        if len(keys) >= 10:
            return await message.answer("Sizda 10 ta faol API kalit bor. Avval /apikeys orqali keraksiz kalitni bekor qiling.")
        key = await create_api_key(
            uid,
            name="Telegram orqali yaratilgan",
            scopes=["read", "write"],
            expires_in_days=90,
        )
        await message.answer(
            "🔐 <b>Soatcha API kaliti yaratildi</b>\n\n"
            f"<code>{key['token']}</code>\n\n"
            "Kalit 90 kun amal qiladi va o‘qish/yozish ruxsatiga ega. "
            "Uni faqat ishonchli MCP mijozining maxfiy token maydoniga kiriting. "
            "Bu xabarni boshqalarga yubormang. Kalit to‘liq faqat hozir ko‘rsatiladi.\n\n"
            "Server: <code>https://soatcha.onrender.com/mcp</code>\n"
            "Keyingi boshqaruv: /apikeys",
        )
    except Exception:
        log.exception("Could not create API key for user %s", uid)
        await message.answer("API kalit yaratilmadi. Birozdan keyin qayta urinib ko‘ring.")


@router.message(Command("apikeys"))
async def show_keys(message: Message):
    if not _private(message):
        return await message.reply("Xavfsizlik uchun /apikeys buyrug‘ini bot bilan shaxsiy chatda yuboring.")
    uid = message.from_user.id
    try:
        await ensure_user(uid)
        keys = await list_api_keys(uid)
        if not keys:
            return await message.answer("Faol API kalitlaringiz yo‘q. Yangi kalit uchun /apikey yuboring.")
        lines = [
            f"• <b>{key['name']}</b> — <code>{key['key_prefix']}…</code> "
            f"({', '.join(key['scopes'])}; {key['expires_at'] or 'muddatsiz'})"
            for key in keys
        ]
        await message.answer(
            "🔑 <b>Faol API kalitlaringiz</b>\n\n" + "\n".join(lines)
            + "\n\nKeraksiz kalitni pastdagi tugma orqali bekor qiling.",
            reply_markup=_keys_markup(keys),
        )
    except Exception:
        log.exception("Could not list API keys for user %s", uid)
        await message.answer("API kalitlarini yuklab bo‘lmadi. Birozdan keyin qayta urinib ko‘ring.")


@router.callback_query(F.data.startswith("apikey:revoke:"))
async def revoke_key(callback: CallbackQuery):
    if not callback.message or callback.message.chat.type != "private":
        return await callback.answer("Kalitlarni faqat bot bilan shaxsiy chatda boshqaring.", show_alert=True)
    try:
        key_id = int(callback.data.rsplit(":", 1)[1])
        if key_id <= 0:
            raise ValueError("invalid key id")
        uid = callback.from_user.id
        await ensure_user(uid)
        revoked = await revoke_api_key(uid, key_id)
        if not revoked:
            return await callback.answer("Kalit topilmadi yoki allaqachon bekor qilingan.", show_alert=True)
        keys = await list_api_keys(uid)
        if keys:
            lines = [
                f"• <b>{key['name']}</b> — <code>{key['key_prefix']}…</code> "
                f"({', '.join(key['scopes'])}; {key['expires_at'] or 'muddatsiz'})"
                for key in keys
            ]
            await callback.message.edit_text(
                "🔑 <b>Faol API kalitlaringiz</b>\n\n" + "\n".join(lines)
                + "\n\nKeraksiz kalitni pastdagi tugma orqali bekor qiling.",
                reply_markup=_keys_markup(keys),
            )
        else:
            await callback.message.edit_text("Faol API kalit qolmadi. Yangi kalit uchun /apikey yuboring.")
        await callback.answer("API kalit bekor qilindi.")
    except Exception:
        log.exception("Could not revoke API key for user %s", callback.from_user.id)
        await callback.answer("Kalitni bekor qilib bo‘lmadi. Qayta urinib ko‘ring.", show_alert=True)
