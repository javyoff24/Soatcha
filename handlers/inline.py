import html
import logging
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Router
from aiogram.types import (
    InlineQuery,
    InlineQueryResultArticle,
    InlineQueryResultsButton,
    InputTextMessageContent,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)

from config import MINIAPP_URL
from db import get_settings, get_wordle_progress, is_user_banned
from miniapp import _wordle_answer, _wordle_day, _wordle_score

router = Router()
log = logging.getLogger(__name__)

# The Telegram direct Mini App link supplied for Soatcha.
MINIAPP_DEEP_LINK = "https://t.me/soatchauzbot/app"
FALLBACK_WEBAPP_URL = "https://soatcha.onrender.com/app"

QUICK_MESSAGES = {
    "salom": ("👋 Salom!", "👋 Salom! Ishlaringiz yaxshimi?"),
    "rahmat": ("🙏 Rahmat", "🙏 Katta rahmat!"),
    "tabrik": ("🎉 Tabrik", "🎉 Sizni chin qalbimdan tabriklayman! Omad va quvonch doim hamrohingiz bo‘lsin!"),
    "tilak": ("✨ Ezgu tilak", "✨ Barcha ezgu niyatlaringiz amalga oshsin! Sizga sog‘lik, baxt va omad tilayman."),
}


def _app_url():
    value = (MINIAPP_URL or "").strip()
    if value.startswith("https://") and "t.me/" not in value:
        return value
    return FALLBACK_WEBAPP_URL


def _safe_timezone(value):
    try:
        return ZoneInfo(value or "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return ZoneInfo("Asia/Tashkent")


def _open_app_markup():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📲 Soatcha Mini App’ni ochish", url=MINIAPP_DEEP_LINK)
    ]])


def _article(result_id, title, message, description):
    return InlineQueryResultArticle(
        id=result_id,
        title=title,
        description=description,
        input_message_content=InputTextMessageContent(
            message_text=message,
            parse_mode="HTML",
            disable_web_page_preview=True,
        ),
        reply_markup=_open_app_markup(),
    )


def _wordle_grid(guesses, puzzle_date):
    rows = []
    for item in (guesses or [])[:6]:
        word = str(item.get("word", "")).lower()
        answer = _wordle_answer(puzzle_date)
        if len(word) != len(answer):
            continue
        marks = _wordle_score(word, answer)
        rows.append("".join({
            "correct": "🟩",
            "present": "🟨",
            "absent": "⬛",
        }.get(mark, "⬛") for mark in marks))
    return "\n".join(rows)


def _help_result():
    return _article(
        "soatcha-help",
        "🔎 Soatcha — inline yordam",
        "<b>Soatcha inline</b>\n\n"
        "🕒 <code>soat</code> — vaqtni ulashish\n"
        "👤 <code>profil</code> — profil kartasi\n"
        "🧩 <code>wordle</code> — bugungi o‘yin natijasi\n"
        "✨ <code>tilak</code> — ezgu tilak\n"
        "🎉 <code>tabrik</code> — tabrik matni\n"
        "⏳ <code>band</code> — Auto Reply xabari\n\n"
        "Yoki pastdagi tugma orqali Mini App’ni oching.",
        "Inline buyruqlar va Mini App’ga tezkor kirish",
    )


async def _build_results(query: InlineQuery):
    user = query.from_user
    term = " ".join((query.query or "").strip().lower().split())
    results = []
    row = None

    # Empty query shows a small, intentional set instead of every possible card.
    if not term:
        row = await get_settings(user.id)
        timezone_name = row.get("timezone") or "Asia/Tashkent"
        now = datetime.now(_safe_timezone(timezone_name))
        results.append(_article(
            "soatcha-time",
            f"🕒 Hozirgi vaqt · {now:%H:%M}",
            f"🕒 <b>{now:%H:%M}</b>  ·  📅 {now:%d.%m.%Y}\n"
            f"🌍 {html.escape(timezone_name)}\n\n<i>Soatcha orqali</i>",
            "Shaxsiy vaqt mintaqangiz bo‘yicha",
        ))
        name = html.escape(" ".join(filter(None, [user.first_name, user.last_name])) or "Soatcha foydalanuvchisi")
        username = f"\n@{html.escape(user.username)}" if user.username else ""
        results.append(_article(
            "soatcha-profile",
            "👤 Profil kartam",
            f"👤 <b>{name}</b>{username}\n✨ <i>Soatcha foydalanuvchisi</i>",
            "Ism va ochiq Telegram username",
        ))
        results.append(await _make_wordle_result(user.id))

        # Show the full capability menu immediately when the user types @soatchauzbot.
        # Each item is a usable inline result, not just a static help list.
        for key in ("salom", "rahmat", "tabrik", "tilak"):
            results.append(_quick_result(key))

        results.append(_article(
            "soatcha-busy-menu",
            "⏳ Auto Reply",
            "⏳ Auto Reply holati va xabaringizni Soatcha sozlamalarida boshqaring.",
            "Shaxsiy bandlik javobi va uning sozlamalari",
        ))
        results.append(_article(
            "soatcha-open-app",
            "📲 Soatcha Mini App",
            "Soat, bio, shrift, vaqt mintaqasi, Auto Reply va boshqa sozlamalarni boshqaring.",
            "Mini App’ni ochish va barcha imkoniyatlardan foydalanish",
        ))
        results.append(_help_result())
        return results

    if term in {"help", "yordam", "?", "nima qila oladi"}:
        return [_help_result()]

    if any(x in term for x in ("soat", "vaqt", "time", "clock")):
        row = await get_settings(user.id)
        timezone_name = row.get("timezone") or "Asia/Tashkent"
        now = datetime.now(_safe_timezone(timezone_name))
        results.append(_article(
            "soatcha-time",
            f"🕒 Hozirgi vaqt · {now:%H:%M}",
            f"🕒 <b>Hozirgi vaqt: {now:%H:%M}</b>\n"
            f"📅 {now:%d.%m.%Y}\n🌍 {html.escape(timezone_name)}\n\n"
            "<i>Soatcha orqali ulashildi</i>",
            f"{timezone_name} vaqt mintaqasi",
        ))

    if any(x in term for x in ("profil", "profile", "men haqimda", "my profile")):
        name = html.escape(" ".join(filter(None, [user.first_name, user.last_name])) or "Soatcha foydalanuvchisi")
        username = f"\n@{html.escape(user.username)}" if user.username else ""
        results.append(_article(
            "soatcha-profile",
            "👤 Profil kartam",
            f"👤 <b>{name}</b>{username}\n✨ <i>Soatcha foydalanuvchisi</i>",
            "Faqat ommaga ko‘rinadigan Telegram profilingiz",
        ))

    if any(x in term for x in ("wordle", "so‘z o‘yini", "soz oyini", "o‘yin", "oyin")):
        results.append(await _make_wordle_result(user.id))

    if any(x in term for x in ("tilak", "wish", "ezgu")):
        results.append(_quick_result("tilak"))
    if any(x in term for x in ("salom", "hello", "hi")):
        results.append(_quick_result("salom"))
    if any(x in term for x in ("rahmat", "thanks", "thank you")):
        results.append(_quick_result("rahmat"))
    if any(x in term for x in ("tabrik", "tug‘ilgan kun", "tugilgan kun", "congrat")):
        results.append(_quick_result("tabrik"))

    if any(x in term for x in ("band", "busy", "autoreply", "auto reply")):
        row = row or await get_settings(user.id)
        if row.get("auto_reply_enabled"):
            message = str(row.get("auto_reply_message") or "").strip()
            if message:
                results.append(_article(
                    "soatcha-busy",
                    "⏳ Mening Auto Reply xabarim",
                    f"⏳ {html.escape(message)}",
                    "Soatcha sozlamangizdagi shaxsiy Auto Reply matni",
                ))
            else:
                results.append(_article(
                    "soatcha-busy-empty",
                    "⏳ Auto Reply matni kiritilmagan",
                    "Soatcha’da Auto Reply xabaringizni sozlang.",
                    "Mini App’da xabar matnini kiriting",
                ))
        else:
            results.append(_article(
                "soatcha-busy-disabled",
                "⏸ Auto Reply o‘chiq",
                "Auto Reply hozir o‘chiq. Uni Soatcha Mini App sozlamalaridan yoqishingiz mumkin.",
                "O‘chiq funksiyani faol deb ko‘rsatmaymiz",
            ))

    if any(x in term for x in ("app", "mini app", "miniapp", "soatcha")):
        results.append(_article(
            "soatcha-open-app",
            "📲 Soatcha Mini App’ni ochish",
            "Soat, bio, Auto Reply va Wordle sozlamalarini Soatcha’da boshqaring.",
            "Soatcha Mini App’ga to‘g‘ridan-to‘g‘ri kirish",
        ))

    if not results:
        results.append(_article(
            "soatcha-no-match",
            "🔎 Bu so‘rov uchun natija topilmadi",
            "Soat, profil, Wordle, tilak, tabrik yoki band deb qidiring.\n"
            "Soatcha Mini App’ni ochish uchun pastdagi tugmani bosing.",
            "Mavjud inline buyruqlarni ko‘rish uchun: yordam",
        ))
    return results[:10]


def _quick_result(key):
    title, message = QUICK_MESSAGES[key]
    return _article(
        f"quick-{key}",
        title,
        html.escape(message),
        "Chatga bir bosishda yuboriladigan tayyor xabar",
    )


async def _make_wordle_result(user_id):
    today = _wordle_day()
    progress = await get_wordle_progress(user_id, today)
    guesses = progress.get("guesses") or []
    status = progress.get("status") or "playing"
    grid = _wordle_grid(guesses, today)
    if status == "won":
        heading = "🎉 Bugungi Wordle — yutdim!"
    elif status == "lost":
        heading = "🧩 Bugungi Wordle — yakunlandi"
    else:
        heading = f"🧩 Bugungi Soatcha Wordle · {len(_wordle_answer(today))} harf"
    body = f"<b>{heading}</b>\n"
    if grid:
        body += f"{grid}\n"
    else:
        body += "Hali urinish qilinmagan.\n"
    body += f"Urinishlar: {len(guesses)}/6"
    return _article(
        "soatcha-wordle",
        heading,
        body,
        "Bugungi shaxsiy o‘yin natijangiz; javob so‘z oshkor qilinmaydi",
    )


@router.inline_query()
async def inline_query_handler(query: InlineQuery):
    try:
        if await is_user_banned(query.from_user.id):
            return await query.answer([], cache_time=1, is_personal=True)
        # Resolve the Wordle item asynchronously only when requested or on empty query.
        term = " ".join((query.query or "").strip().lower().split())
        if not term or any(x in term for x in ("wordle", "so‘z o‘yini", "soz oyini", "o‘yin", "oyin")):
            # Avoid duplicate work and keep the user's game state private.
            pass
        results = await _build_results(query)
        if not term or any(x in term for x in ("wordle", "so‘z o‘yini", "soz oyini", "o‘yin", "oyin")):
            results = [await _make_wordle_result(query.from_user.id) if r.result_id == "soatcha-wordle" else r for r in results]
        await query.answer(
            results,
            cache_time=3,
            is_personal=True,
            button=InlineQueryResultsButton(
                text="📲 Soatcha Mini App’ni ochish",
                web_app=WebAppInfo(url=_app_url()),
            ),
        )
    except Exception:
        log.exception("Soatcha inline query failed for user %s", query.from_user.id)
        await query.answer([], cache_time=1, is_personal=True)
