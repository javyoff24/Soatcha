import base64
import hashlib
import hmac
import json
import logging
import re
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qsl
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiohttp import web
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from db import get_settings, set_value, is_user_banned, update_telegram_profile, get_wordle_progress, submit_wordle_guess, auto_reply_stats
from services.userbot import userbot
from fonts import FONTS

log = logging.getLogger(__name__)
ALLOWED_TIMEZONES = {
    "Asia/Tashkent", "Europe/Istanbul", "Europe/Moscow",
    "Asia/Dubai", "Europe/London", "Asia/Almaty", "Asia/Yekaterinburg",
    "America/New_York", "America/Los_Angeles",
}


def validate_init_data(init_data: str, bot_token: str):
    if not init_data or len(init_data) > 8192:
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Telegram ma’lumotlari topilmadi. Mini App’ni bot tugmasidan oching."}), content_type="application/json")
    if not bot_token:
        log.error("Mini App authentication failed: BOT_TOKEN is empty")
        raise web.HTTPInternalServerError(text=json.dumps({"error": "Server sozlamasida BOT_TOKEN topilmadi."}), content_type="application/json")
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True, max_num_fields=64)
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate initData fields")
        values = dict(pairs)
        received_hash = values.pop("hash")
        auth_date = int(values["auth_date"])
        user = json.loads(values["user"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        log.warning("Mini App initData malformed; length=%s", len(init_data))
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Telegram tasdiqlash ma’lumoti noto‘g‘ri. Mini App’ni bot tugmasidan qayta oching."}), content_type="application/json")

    # First validate the bot-authenticated HMAC format. Telegram's HMAC check
    # includes every field except "hash", including "signature" when present.
    secret_key = hmac.new(bot_token.encode(), b"WebAppData", hashlib.sha256).digest()
    data_check_string = "\n".join(
        f"{key}={value}" for key, value in sorted(values.items())
    )
    expected_hash = hmac.new(
        secret_key, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    valid = hmac.compare_digest(expected_hash, received_hash)

    # Some Telegram-compatible clients provide the official third-party
    # Ed25519 signature. Verify it against Telegram's production public key
    # and this bot's numeric ID; never trust initDataUnsafe or skip validation.
    if not valid and values.get("signature"):
        try:
            bot_id = bot_token.split(":", 1)[0]
            if not bot_id.isdigit():
                raise ValueError("invalid bot id in token")
            signed_fields = {
                key: value for key, value in values.items()
                if key not in ("hash", "signature")
            }
            signed_data = (
                f"{bot_id}:WebAppData\n"
                + "\n".join(
                    f"{key}={value}" for key, value in sorted(signed_fields.items())
                )
            )
            signature_text = values["signature"]
            signature_bytes = base64.urlsafe_b64decode(
                signature_text + "=" * (-len(signature_text) % 4)
            )
            public_key = Ed25519PublicKey.from_public_bytes(
                bytes.fromhex("e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d")
            )
            public_key.verify(signature_bytes, signed_data.encode("utf-8"))
            valid = True
            log.info("Mini App initData verified with Telegram Ed25519 signature")
        except Exception as exc:
            log.warning("Mini App Ed25519 validation failed: %s", type(exc).__name__)

    if not valid:
        log.warning(
            "Mini App initData signature mismatch; fields=%s signature_present=%s auth_date=%s",
            ",".join(sorted(values.keys())), "signature" in values, auth_date,
        )
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Telegram imzosi tasdiqlanmadi. Botni Telegram ichidan qayta oching va bot tokeni sozlamasini tekshiring."}), content_type="application/json")

    now = int(time.time())
    if auth_date > now + 60 or now - auth_date > 86400:
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Mini App sessiyasi eskirgan. Botni qayta oching."}), content_type="application/json")
    if not isinstance(user, dict) or not user.get("id"):
        raise web.HTTPUnauthorized(text=json.dumps({"error": "Telegram foydalanuvchisi aniqlanmadi."}), content_type="application/json")
    return user

@web.middleware
async def miniapp_auth_middleware(request, handler):
    is_private_v1 = request.path.startswith("/api/v1/") and request.path not in ("/api/v1/", "/api/v1/openapi.json")
    is_key_management = request.path == "/api/v1/keys" or request.path.startswith("/api/v1/keys/")
    is_miniapp_api = request.path.startswith("/api/miniapp")
    if is_miniapp_api or is_private_v1:
        user = None
        # Mini App account-linking and settings routes must never accept API keys.
        # API keys are limited to /api/v1; key management itself requires initData.
        if is_private_v1 and not is_key_management:
            from api_keys import request_api_key, authenticate_api_key
            raw_key = request_api_key(request)
            if raw_key:
                user = await authenticate_api_key(raw_key)
                if not user:
                    raise web.HTTPUnauthorized(text=json.dumps({"error":"API kalit noto‘g‘ri, muddati tugagan yoki bekor qilingan."}), content_type="application/json")
        if user is None:
            init_data = request.headers.get("X-Telegram-Init-Data", "")
            user = validate_init_data(init_data, request.app.get("bot_token", ""))
        if await is_user_banned(int(user["id"])):
            raise web.HTTPForbidden(text=json.dumps({"error": "Ushbu xizmatdan foydalanishingiz cheklangan."}), content_type="application/json")
        if user.get("_auth_method") == "api_key" and request.path.startswith("/api/v1/"):
            from api_keys import require_scope
            require_scope(user, "read" if request.method in ("GET", "HEAD", "OPTIONS") else "write")
        request["tg_user"] = user
    return await handler(request)


def _safe_list(value, max_items, max_length):
    if not isinstance(value, list) or len(value) > max_items:
        raise ValueError("Ro‘yxatdagi elementlar soni noto‘g‘ri.")
    cleaned = []
    seen = set()
    for item in value:
        item = str(item).strip().lstrip("@")
        if not item or len(item) > max_length:
            raise ValueError("Ro‘yxatdagi qiymat noto‘g‘ri.")
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
    return cleaned


def _time_value(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("Vaqt HH:MM formatida bo‘lishi kerak.")
    return value


def _serialize(row, user):
    def list_field(name):
        try:
            value = json.loads(row.get(name) or "[]")
            return value if isinstance(value, list) else []
        except (TypeError, ValueError):
            return []
    return {
        "user": {"first_name": str(user.get("first_name") or "")[:64]},
        "connected": bool(row.get("session")),
        "account_name": row.get("first_name") or "",
        "last_name": row.get("last_name") or "",
        "original_bio": row.get("original_bio") or "",
        "bio_text": row.get("bio_text") or "",
        "bio_enabled": bool(row.get("bio_enabled")),
        "bio_templates": list_field("bio_templates"),
        "bio_font": row.get("bio_font") or "plain",
        "clock_enabled": bool(row.get("clock_enabled")),
        "separator": row.get("separator") or "|",
        "font_name": row.get("font_name") or "plain",
        "timezone": row.get("timezone") or "Asia/Tashkent",
        "auto_reply_enabled": bool(row.get("auto_reply_enabled")),
        "auto_reply_mode": row.get("auto_reply_mode") or "both",
        "auto_reply_away": bool(row.get("auto_reply_away")),
        "auto_reply_message": row.get("auto_reply_message") or "",
        "auto_reply_start": row.get("auto_reply_start") or "22:00",
        "auto_reply_end": row.get("auto_reply_end") or "08:00",
        "auto_reply_cooldown_hours": int(row.get("auto_reply_cooldown_hours") or 0),
        "auto_reply_ignore_contacts": bool(row.get("auto_reply_ignore_contacts")),
        "auto_reply_exceptions": list_field("auto_reply_exceptions"),
        "auto_reply_rules": list_field("auto_reply_rules"),
    }


async def miniapp_index(request):
    return web.FileResponse(request.app["miniapp_path"])


async def landing_page(request):
    """Public browser landing page; Mini App APIs remain Telegram-authenticated."""
    landing_path = Path(__file__).resolve().parent / "landing.html"
    username = str(request.app.get("bot_username") or "").strip().lstrip("@")
    if not username:
        # The bot username is populated from Telegram getMe during startup.
        raise web.HTTPServiceUnavailable(text="Telegram bot link is temporarily unavailable.")
    page = landing_path.read_text(encoding="utf-8")
    bot_url = f"https://t.me/{username}"
    page = page.replace("{{BOT_URL}}", bot_url).replace("{{BOT_USERNAME}}", "@" + username)
    return web.Response(text=page, content_type="text/html", charset="utf-8")


async def privacy_policy(request):
    policy_path = Path(__file__).resolve().parent / "privacy.html"
    return web.FileResponse(policy_path)


async def miniapp_settings(request):
    user = request["tg_user"]
    await update_telegram_profile(user["id"], user.get("first_name"), user.get("last_name"), user.get("username"))
    row = await get_settings(int(user["id"]))
    return web.json_response(_serialize(row, user))


async def miniapp_auto_reply_stats(request):
    user = request["tg_user"]
    stats = await auto_reply_stats(int(user["id"]))
    return web.json_response({
        "total": int(stats.get("total") or 0),
        "people": int(stats.get("people") or 0),
    })


async def miniapp_save_settings(request):
    user = request["tg_user"]
    uid = int(user["id"])
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("Sozlamalar formati noto‘g‘ri.")

        row = await get_settings(uid)
        timezone = body.get("timezone", row.get("timezone") or "Asia/Tashkent")
        if timezone not in ALLOWED_TIMEZONES:
            raise ValueError("Vaqt mintaqasi ro‘yxatdan tanlanishi kerak.")
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError:
            raise ValueError("Vaqt mintaqasi mavjud emas.")

        separator = body.get("separator", row.get("separator") or "|")
        if separator not in ("|", "•", "—", "⏰"):
            raise ValueError("Ajratgich noto‘g‘ri.")
        font_name = body.get("font_name", row.get("font_name") or "plain")
        if font_name not in FONTS:
            raise ValueError("Raqam shriftini ro‘yxatdan tanlang.")

        values = {"timezone": timezone, "separator": separator, "font_name": font_name}
        if "clock_enabled" in body:
            values["clock_enabled"] = bool(body["clock_enabled"])
        for key, value in values.items():
            await set_value(key, value, uid)

        if body.get("restore_name"):
            await set_value("clock_enabled", False, uid)
            if not await userbot.update_profile(
                uid, first_name=row.get("first_name") or "",
                last_name=row.get("last_name") or "",
            ):
                await set_value("clock_enabled", bool(row.get("clock_enabled")), uid)
                raise RuntimeError("Asl ismni tiklab bo‘lmadi. Qayta urinib ko‘ring.")
        elif "clock_enabled" in body or any(k in body for k in ("timezone", "separator", "font_name")):
            latest = await get_settings(uid)
            if latest.get("clock_enabled"):
                now_text = datetime.now(ZoneInfo(timezone)).strftime("%H:%M")
                if not await userbot.update_clock(uid, now_text):
                    raise RuntimeError("Ismga soatni qo‘llab bo‘lmadi. Telegram ulanishini tekshiring.")
            elif "clock_enabled" in body and not body["clock_enabled"]:
                if not await userbot.update_profile(
                    uid, first_name=row.get("first_name") or "",
                    last_name=row.get("last_name") or "",
                ):
                    raise RuntimeError("Soat o‘chirildi, lekin asl ismni tiklash muvaffaqiyatsiz.")

        bio_font = body.get("bio_font", row.get("bio_font") or "plain")
        from bio_fonts import BIO_FONTS, apply_bio_font
        if bio_font not in BIO_FONTS:
            raise ValueError("Bio shriftini ro‘yxatdan tanlang.")
        bio_font_changed = bio_font != (row.get("bio_font") or "plain")
        if "bio_font" in body:
            await set_value("bio_font", bio_font, uid)
            if bio_font_changed and "bio_templates" not in body and "bio_text" not in body:
                if row.get("bio_enabled"):
                    from services.bio import refresh_bio
                    if not await refresh_bio(uid):
                        raise RuntimeError("Bio shriftini yangilab bo‘lmadi.")
                elif row.get("bio_text"):
                    styled_existing = apply_bio_font(row.get("bio_text") or "", bio_font)
                    if not await userbot.update_profile(uid, about=styled_existing[:70]):
                        raise RuntimeError("Bio shriftini yangilab bo‘lmadi.")

        if "bio_templates" in body:
            templates = body["bio_templates"]
            if not isinstance(templates, list) or len(templates) > 5:
                raise ValueError("Ko‘pi bilan 5 ta bio shablon qo‘shish mumkin.")
            clean_templates = []
            for item in templates:
                if not isinstance(item, dict):
                    raise ValueError("Bio shabloni formati noto‘g‘ri.")
                kind = item.get("type")
                template = str(item.get("template") or "").strip()
                if kind not in ("ramadan", "newyear", "birthday", "annual", "fixed", "navruz"):
                    raise ValueError("Bio shablon turi noto‘g‘ri.")
                if not template or len(template) > 70 or "{days}" not in template:
                    raise ValueError("Bio matnida {days} bo‘lishi va 70 belgidan oshmasligi kerak.")
                clean = {"type": kind, "template": template}
                if kind == "fixed":
                    target = str(item.get("date") or "")
                    datetime.strptime(target, "%Y-%m-%d")
                    clean["date"] = target
                elif kind in ("birthday", "annual"):
                    month, day = int(item.get("month", 0)), int(item.get("day", 0))
                    datetime(2024, month, day)
                    clean.update({"month": month, "day": day})
                clean_templates.append(clean)
            await set_value("bio_templates", json.dumps(clean_templates, ensure_ascii=False), uid)
            if "bio_enabled" in body:
                await set_value("bio_enabled", bool(body["bio_enabled"]), uid)
            latest = await get_settings(uid)
            if latest.get("bio_enabled") and clean_templates:
                from services.bio import refresh_bio
                if not await refresh_bio(uid):
                    raise RuntimeError("Bio shablonini Telegram profiliga yozib bo‘lmadi.")
            elif not latest.get("bio_enabled"):
                if not await userbot.update_profile(uid, about=row.get("original_bio") or ""):
                    raise RuntimeError("Asl bio tiklanmadi. Telegram ulanishini tekshiring.")

        if "bio_enabled" in body and "bio_templates" not in body:
            enabled = bool(body["bio_enabled"])
            await set_value("bio_enabled", enabled, uid)
            if enabled:
                from services.bio import refresh_bio
                if not await refresh_bio(uid):
                    await set_value("bio_enabled", False, uid)
                    raise ValueError("Avval bio shablonini qo‘shing yoki bio’ni tekshiring.")
            elif not await userbot.update_profile(uid, about=row.get("original_bio") or ""):
                await set_value("bio_enabled", True, uid)
                raise RuntimeError("Asl bio tiklanmadi.")

        if "bio_text" in body:
            bio_text = str(body.get("bio_text") or "").strip()
            if len(bio_text) > 70:
                raise ValueError("Telegram bio 70 belgidan oshmasligi kerak.")
            changed = bio_text != (row.get("bio_text") or "")
            if changed:
                await set_value("bio_text", bio_text, uid)
            await set_value("bio_enabled", False, uid)
            if changed or row.get("bio_enabled") or bio_font_changed:
                styled_bio = apply_bio_font(bio_text, bio_font) if bio_text else (row.get("original_bio") or "")
                if not await userbot.update_profile(uid, about=styled_bio[:70]):
                    raise RuntimeError("Bio Telegram profiliga yozilmadi.")

        mode = body.get("auto_reply_mode", row.get("auto_reply_mode") or "both")
        if mode not in ("always", "manual", "schedule", "both"):
            raise ValueError("Auto Reply rejimi noto‘g‘ri.")
        message = str(body.get("auto_reply_message", row.get("auto_reply_message") or "")).strip()
        if len(message) > 4000:
            raise ValueError("Javob matni 4000 belgidan oshmasin.")
        cooldown = int(body.get("auto_reply_cooldown_hours", row.get("auto_reply_cooldown_hours", 6)))
        if not 0 <= cooldown <= 168:
            raise ValueError("Takrorlash oralig‘i 0–168 soat bo‘lishi kerak.")
        exceptions = _safe_list(body.get("auto_reply_exceptions", json.loads(row.get("auto_reply_exceptions") or "[]")), 100, 64)
        rules = body.get("auto_reply_rules", json.loads(row.get("auto_reply_rules") or "[]"))
        if not isinstance(rules, list) or len(rules) > 20:
            raise ValueError("Ko‘pi bilan 20 ta kalit so‘z qoidasi kiriting.")
        clean_rules = []
        for rule in rules:
            if not isinstance(rule, dict):
                raise ValueError("Kalit so‘z qoidasi noto‘g‘ri.")
            keywords = rule.get("keywords", [])
            if isinstance(keywords, str):
                keywords = [keywords]
            keywords = _safe_list(keywords, 10, 64)
            reply = str(rule.get("reply") or "").strip()
            if not keywords or not reply or len(reply) > 1000:
                raise ValueError("Kalit so‘z va javobni tekshiring (javob 1000 belgigacha).")
            clean_rules.append({"keywords": keywords, "reply": reply})
        start_time = _time_value(body.get("auto_reply_start", row.get("auto_reply_start") or "22:00"))
        end_time = _time_value(body.get("auto_reply_end", row.get("auto_reply_end") or "08:00"))
        auto_values = {
            "auto_reply_enabled": bool(body.get("auto_reply_enabled", row.get("auto_reply_enabled"))),
            "auto_reply_mode": mode,
            "auto_reply_away": bool(body.get("auto_reply_away", row.get("auto_reply_away"))),
            "auto_reply_message": message,
            "auto_reply_start": start_time,
            "auto_reply_end": end_time,
            "auto_reply_cooldown_hours": cooldown,
            "auto_reply_ignore_contacts": bool(body.get("auto_reply_ignore_contacts", row.get("auto_reply_ignore_contacts"))),
            "auto_reply_exceptions": json.dumps(exceptions, ensure_ascii=False),
            "auto_reply_rules": json.dumps(clean_rules, ensure_ascii=False),
        }
        for key, value in auto_values.items():
            await set_value(key, value, uid)

        updated = await get_settings(uid)
        return web.json_response(_serialize(updated, user))
    except (ValueError, TypeError, KeyError) as exc:
        return web.json_response({"error": str(exc)}, status=400)
    except Exception:
        log.exception("Mini App settings save failed for user %s", uid)
        return web.json_response({"error": "Saqlashda server xatoligi. Keyinroq qayta urinib ko‘ring."}, status=500)


# Shared Uzbek dictionary. The source file contains 30k+ Cyrillic lemmas;
# normalize it to the ASCII Latin input alphabet used by the five-cell board.
_WORDLE_CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l",
    "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
    "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch",
    "ш": "sh", "ъ": "", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ё": "yo", "қ": "q", "ғ": "g", "ў": "o", "ҳ": "h",
}
_WORDLE_FALLBACK = """
salom bahor qalam kitob makon bulut sovuq issiq kecha bugun daryo yangi
yomon yaqin oydin inson yurak safar zamon qator tinch sanoq shart shaxs
sholi shoir sokin qayta tugma belgi shifo sifat qayiq quyon olcha limon
banan qovun tarix sanat maysa osmon tungi uzbek gozal adash baroq qoida
atlas anhor arzon asbob avlod ayvon baland darak davom doira donor fayzli
faraz fazon foyda gilam gilos hamma hayot hovli hunar jahon javob jigar
jiyan kanal karam kasal kelin ketdi kishi kocha kulgi kumush kurak kuyov
lampa libos lochin lugat mahor manti mashq mayda mayin mebel mezon muhim
nafas namoz nasib nazar necha niyat nomus novda oddiy olmos ombor orali
ovqat parda paydo pilla piyoz qabul qadam qahva qizil qiyin qobiq qolip
qonun qulay ravoq ravon sabab saboq sahna sahro salat sariq savdo sekin
sigir siyoh surat tabib talab tanga tanho temir terak tirik tizim tuman
tuzuk ulash ustoz vatan vazir xabar xalos xamir xarid xayol xolis yadro
yengil yigit yogin yolga zafar zarar ziyo
"""

def _load_wordle_dictionary():
    source = Path(__file__).resolve().parent / "data" / "uzbek_words_cyrillic.txt"
    dictionary = set()
    try:
        for raw in source.read_text(encoding="utf-8").splitlines():
            word = raw.strip().lower()
            if not word:
                continue
            latin = "".join(_WORDLE_CYRILLIC.get(char, "") for char in word)
            if latin:
                dictionary.add(latin)
    except OSError:
        log.exception("Uzbek Wordle dictionary file could not be loaded")
    if len(dictionary) < 10000:
        dictionary.update(_WORDLE_FALLBACK.split())
    allowed = {word for word in dictionary if re.fullmatch(r"[a-z]{5}", word)}
    allowed.update(_WORDLE_FALLBACK.split())
    return frozenset(dictionary), frozenset(allowed)

WORDLE_DICTIONARY, _WORDLE_ALL_WORDS = _load_wordle_dictionary()
WORDLE_ALLOWED = frozenset(
    word for word in WORDLE_DICTIONARY
    if re.fullmatch(r"[a-z]{3,9}", word)
)
# The old 5-letter pool remains available for the launch-day puzzle.
WORDLE_ANSWERS_BY_LENGTH = {
    size: tuple(sorted(
        (word for word in WORDLE_ALLOWED if len(word) == size),
        key=lambda word: hashlib.sha256(("soatcha-wordle:" + word).encode()).digest(),
    ))
    for size in range(3, 10)
}
_WORDLE_LEGACY_ANSWERS = tuple("""
salom bahor qalam kitob makon bulut sovuq issiq kecha bugun daryo yangi
yomon yaqin oydin inson yurak safar zamon qator tinch sanoq shart shaxs
sholi shoir sokin qayta tugma belgi shifo sifat qayiq quyon olcha limon
banan qovun tarix sanat maysa osmon tungi uzbek gozal adash baroq qoida
""".split())
WORDLE_START_DATE = date(2026, 12, 6)


def _wordle_day():
    return datetime.now(ZoneInfo("Asia/Tashkent")).date()


def _wordle_length(puzzle_date):
    # Keep the launch-day answer stable; choose a deterministic 3–9 length
    # for each later date so every player receives the same daily challenge.
    if puzzle_date <= WORDLE_START_DATE:
        return 5
    digest = hashlib.sha256(("soatcha-wordle-length:" + puzzle_date.isoformat()).encode()).digest()
    return 3 + (int.from_bytes(digest[:4], "big") % 7)


def _wordle_answer(puzzle_date):
    if puzzle_date <= WORDLE_START_DATE:
        offset = (puzzle_date - WORDLE_START_DATE).days
        return _WORDLE_LEGACY_ANSWERS[offset % len(_WORDLE_LEGACY_ANSWERS)]
    size = _wordle_length(puzzle_date)
    pool = WORDLE_ANSWERS_BY_LENGTH[size]
    if not pool:
        raise RuntimeError(f"Wordle dictionary has no {size}-letter words")
    digest = hashlib.sha256(("soatcha-wordle-answer:" + puzzle_date.isoformat()).encode()).digest()
    return pool[int.from_bytes(digest[4:8], "big") % len(pool)]


def _wordle_score(guess, answer):
    marks = ["absent"] * len(guess)
    remaining = Counter(answer)
    for i, char in enumerate(guess):
        if char == answer[i]:
            marks[i] = "correct"
            remaining[char] -= 1
    for i, char in enumerate(guess):
        if marks[i] == "absent" and remaining[char] > 0:
            marks[i] = "present"
            remaining[char] -= 1
    return marks


def _validate_wordle_guess(value, puzzle_date):
    """Normalize and validate a guess against the exact daily puzzle length."""
    if not isinstance(value, str):
        raise ValueError("So‘zni matn ko‘rinishida yuboring.")
    guess = value.strip().lower()
    guess = guess.translate(str.maketrans({"’": "", "ʻ": "", "‘": "", "`": "", "'": ""}))
    expected_length = _wordle_length(puzzle_date)
    if not re.fullmatch(r"[a-z]{3,9}", guess) or len(guess) != expected_length:
        raise ValueError(f"Bugungi so‘z {expected_length} ta lotin harfidan iborat bo‘lishi kerak.")
    if guess not in WORDLE_ALLOWED:
        raise ValueError("Bu so‘z lug‘atda topilmadi. Boshqa o‘zbekcha so‘zni kiriting.")
    return guess


def _wordle_payload(progress, puzzle_date):
    guesses = progress["guesses"]
    return {
        "date": puzzle_date.isoformat(),
        "attempts": len(guesses),
        "max_attempts": 6,
        "word_length": _wordle_length(puzzle_date),
        "guesses": [
            {"word": item["word"], "marks": _wordle_score(item["word"], _wordle_answer(puzzle_date))}
            for item in guesses
        ],
        "status": progress["status"],
        "remaining": max(0, 6 - len(guesses)),
        "dictionary_size": len(WORDLE_DICTIONARY),
        "guess_dictionary_size": len(WORDLE_ALLOWED),
        **({"answer": _wordle_answer(puzzle_date)} if progress["status"] == "lost" else {}),
    }


async def miniapp_wordle(request):
    uid = int(request["tg_user"]["id"])
    puzzle_date = _wordle_day()
    progress = await get_wordle_progress(uid, puzzle_date)
    return web.json_response(_wordle_payload(progress, puzzle_date), headers={"Cache-Control": "no-store, max-age=0", "Pragma": "no-cache"})


async def miniapp_wordle_guess(request):
    uid = int(request["tg_user"]["id"])
    puzzle_date = _wordle_day()
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("So‘z noto‘g‘ri formatda yuborildi.")
        guess = _validate_wordle_guess(body.get("guess"), puzzle_date)
        answer = _wordle_answer(puzzle_date)
        progress = await submit_wordle_guess(uid, puzzle_date, guess, answer)
        payload = _wordle_payload(progress, puzzle_date)
        if progress["status"] != "playing" and not progress["accepted"]:
            return web.json_response(payload, status=409, headers={"Cache-Control": "no-store, max-age=0", "Pragma": "no-cache"})
        return web.json_response(payload, headers={"Cache-Control": "no-store, max-age=0", "Pragma": "no-cache"})
    except ValueError as exc:
        return web.json_response({"error": str(exc)}, status=400)
    except Exception:
        log.exception("Daily word puzzle failed for user %s", uid)
        return web.json_response({"error": "O‘yinni yuklashda xatolik. Qayta urinib ko‘ring."}, status=500)


def setup_miniapp_routes(app, bot_token, miniapp_path):
    app["bot_token"] = bot_token
    app["miniapp_path"] = miniapp_path
    app.middlewares.append(miniapp_auth_middleware)
    assets_dir = Path(miniapp_path).resolve().parent / "assets"
    app.router.add_static("/webapp/assets/", str(assets_dir), show_index=False)
    app.router.add_get("/app", miniapp_index)
    app.router.add_get("/privacy", privacy_policy)
    app.router.add_get("/api/miniapp", miniapp_settings)
    app.router.add_get("/api/miniapp/autoreply/stats", miniapp_auto_reply_stats)
    app.router.add_get("/api/miniapp/wordle", miniapp_wordle)
    app.router.add_post("/api/miniapp/wordle/guess", miniapp_wordle_guess)
    app.router.add_post("/api/miniapp/settings", miniapp_save_settings)
    from miniapp_auth import auth_start, auth_code, auth_password, auth_cancel
    from api_v1 import setup_api_v1_routes
    setup_api_v1_routes(app)
    from mcp_server import setup_mcp_routes
    setup_mcp_routes(app)
    app.router.add_post("/api/miniapp/auth/start", auth_start)
    app.router.add_post("/api/miniapp/auth/code", auth_code)
    app.router.add_post("/api/miniapp/auth/password", auth_password)
    app.router.add_post("/api/miniapp/auth/cancel", auth_cancel)
