import asyncio
import logging
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from aiohttp import web
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import (
    SessionPasswordNeededError, PhoneCodeInvalidError, PhoneCodeExpiredError,
    PhoneNumberInvalidError, PasswordHashInvalidError, FloodWaitError, RPCError,
)
from telethon.tl.functions.users import GetFullUserRequest

from config import API_ID, API_HASH
from db import get_settings, save_session, set_value
from services.userbot import userbot

log = logging.getLogger(__name__)
_pending = {}
_lock = asyncio.Lock()
TTL_SECONDS = 600


def _json_error(message, status=400):
    return web.json_response({"error": message}, status=status)


async def _get_pending(uid):
    item = _pending.get(uid)
    if not item:
        return None
    if time.time() - item["created"] > TTL_SECONDS:
        _pending.pop(uid, None)
        try:
            await item["client"].disconnect()
        except Exception:
            pass
        return None
    return item


async def _discard(uid):
    item = _pending.pop(uid, None)
    if item:
        try:
            await item["client"].disconnect()
        except Exception:
            log.exception("Mini App auth client cleanup failed")


async def _finish(uid, item):
    client = item["client"]
    me = await client.get_me()
    full = await client(GetFullUserRequest(me))
    original_bio = full.full_user.about or ""
    await save_session(client.session.save(), uid)
    await set_value("first_name", me.first_name or "", uid)
    await set_value("last_name", me.last_name or "", uid)
    await set_value("original_bio", original_bio, uid)
    await set_value("clock_enabled", True, uid)
    await set_value("timezone", "Asia/Tashkent", uid)
    await _discard(uid)
    await userbot.close(uid)
    now = datetime.now(ZoneInfo("Asia/Tashkent")).strftime("%H:%M")
    await userbot.update_clock(uid, now)
    return {"connected": True, "first_name": me.first_name or "", "message": "Telegram akkauntingiz ulandi!"}


async def auth_start(request):
    uid = int(request["tg_user"]["id"])
    row = await get_settings(uid)
    if row.get("session"):
        return web.json_response({"connected": True, "message": "Akkaunt allaqachon ulangan."})
    try:
        body = await request.json()
        phone = re.sub(r"[\s()\-]", "", str(body.get("phone") or ""))
        if not phone.startswith("+") or not phone[1:].isdigit() or not 8 <= len(phone) <= 16:
            return _json_error("Telefon raqamni xalqaro formatda kiriting. Masalan: +998901234567.")
        if not API_ID or not API_HASH:
            return _json_error("Serverda Telegram API_ID/API_HASH sozlanmagan.", 500)
        await _discard(uid)
        client = TelegramClient(StringSession(), API_ID, API_HASH)
        await client.connect()
        sent = await client.send_code_request(phone)
        _pending[uid] = {
            "client": client, "phone": phone,
            "phone_code_hash": sent.phone_code_hash,
            "created": time.time(), "attempts": 0,
        }
        return web.json_response({"step": "code", "message": "Tasdiqlash kodi Telegram ilovangizga yuborildi."})
    except PhoneNumberInvalidError:
        return _json_error("Telefon raqami Telegram tomonidan qabul qilinmadi.")
    except FloodWaitError as exc:
        return _json_error(f"Telegram vaqtincha chekladi. {exc.seconds} soniyadan keyin urinib ko‘ring.", 429)
    except RPCError as exc:
        log.warning("Mini App send-code RPC error: %s", type(exc).__name__)
        return _json_error("Telegram kod yubora olmadi. Raqamni va API sozlamalarini tekshiring.")
    except Exception:
        log.exception("Mini App auth start failed for user %s", uid)
        return _json_error("Ulanishni boshlashda server xatoligi.", 500)


async def auth_code(request):
    uid = int(request["tg_user"]["id"])
    item = await _get_pending(uid)
    if not item:
        return _json_error("Ulanish sessiyasi tugagan. Qaytadan boshlang.", 410)
    try:
        body = await request.json()
        code = re.sub(r"\s+", "", str(body.get("code") or ""))
        if not code.isdigit() or not 4 <= len(code) <= 8:
            return _json_error("Telegram kodini 4–8 ta raqam bilan kiriting.")
        item["attempts"] += 1
        if item["attempts"] > 5:
            await _discard(uid)
            return _json_error("Urinishlar soni oshdi. Qaytadan boshlang.", 429)
        try:
            await item["client"].sign_in(
                phone=item["phone"], code=code,
                phone_code_hash=item["phone_code_hash"],
            )
        except SessionPasswordNeededError:
            item["password_required"] = True
            return web.json_response({"step": "password", "message": "Ikki bosqichli himoya parolini kiriting."})
        except PhoneCodeInvalidError:
            return _json_error("Kod noto‘g‘ri. Qayta tekshiring.")
        except PhoneCodeExpiredError:
            return _json_error("Kod muddati tugagan. Qaytadan kod so‘rang.", 410)
        return web.json_response(await _finish(uid, item))
    except FloodWaitError as exc:
        return _json_error(f"Telegram vaqtincha chekladi. {exc.seconds} soniya kuting.", 429)
    except Exception:
        log.exception("Mini App code verification failed for user %s", uid)
        return _json_error("Kodni tekshirishda xatolik yuz berdi.", 500)


async def auth_password(request):
    uid = int(request["tg_user"]["id"])
    item = await _get_pending(uid)
    if not item or not item.get("password_required"):
        return _json_error("2FA tasdiqlash bosqichi faol emas. Qaytadan boshlang.", 410)
    try:
        body = await request.json()
        password = str(body.get("password") or "")
        if not password or len(password) > 256:
            return _json_error("2FA parolini kiriting.")
        try:
            await item["client"].sign_in(password=password)
        except PasswordHashInvalidError:
            return _json_error("2FA paroli noto‘g‘ri.")
        return web.json_response(await _finish(uid, item))
    except FloodWaitError as exc:
        return _json_error(f"Telegram vaqtincha chekladi. {exc.seconds} soniya kuting.", 429)
    except Exception:
        log.exception("Mini App 2FA verification failed for user %s", uid)
        return _json_error("2FA tekshiruvida xatolik yuz berdi.", 500)


async def auth_cancel(request):
    uid = int(request["tg_user"]["id"])
    await _discard(uid)
    return web.json_response({"cancelled": True})
