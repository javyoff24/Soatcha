import html
import logging
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Router
from aiogram.types import InlineQuery, InlineQueryResultArticle, InputTextMessageContent

from config import MINIAPP_URL
from db import get_settings, get_wordle_progress, is_user_banned
from miniapp import _wordle_answer, _wordle_day, _wordle_score

router = Router()
log = logging.getLogger(__name__)

QUICK_MESSAGES = [
    ("salom", "👋 Salom! Ishlaringiz yaxshimi?"),
    ("rahmat", "🙏 Katta rahmat!"),
    ("tabrik", "🎉 Sizni chin qalbimdan tabriklayman! Omad va quvonch doim hamrohingiz bo‘lsin!"),
    ("tilak", "✨ Barcha ezgu niyatlaringiz amalga oshsin! Sizga sog‘lik, baxt va omad tilayman."),
]


def _safe_timezone(value):
    try:
        return ZoneInfo(value or "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return ZoneInfo("Asia/Tashkent")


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
    )


def _wordle_grid(guesses, puzzle_date):
    rows = []
    for item in guesses[:6]:
        word = str(item.get("word", "")).lower()
        if len(word) != 5:
            continue
        marks = _wordle_score(word, _wordle_answer(puzzle_date))
        rows.append("".join({"correct": "🟩", "present": "🟨", "absent": "⬛"}.get(mark, "⬛") for mark in marks))
    return "\n".join(rows)


async def _build_results(query: InlineQuery):
    user = query.from_user
    term = (query.query or "").strip().lower()
    results = []
    row = None

    wants_settings = any(word in term for word in ("soat", "vaqt", "time", "band", "busy", "wordle", "profil", "profile"))
    if wants_settings:
        row = await get_settings(user.id)

    if not term or any(word in term for word in ("soat", "vaqt", "time")):
        timezone_name = (row or {}).get("timezone") or "Asia/Tashkent"
        now = datetime.now(_safe_timezone(timezone_name))
        time_text = now.strftime("%H:%M")
        date_text = now.strftime("%d.%m.%Y")
        results.append(_article(
            "soatcha-time",
            f"🕒 Hozirgi vaqt — {time_text}",
            f"🕒 <b>Hozirgi vaqt:</b> {time_text}\n📅 {date_text}\n🌍 {html.escape(timezone_name)}\n\n<i>Soatcha orqali ulashildi</i>",
            "O‘zingizning vaqt mintaqangiz bo‘yicha hozirgi vaqt",
        ))

    if not term or any(word in term for word in ("profil", "profile", "men haqimda")):
        full_name = html.escape(" ".join(filter(None, [user.first_name, user.last_name])) or "Soatcha foydalanuvchisi")
        username = f"@{html.escape(user.username)}" if user.username else ""
        username_line = f"\n{username}" if username else ""
        results.append(_article(
            "soatcha-profile",
            "👤 Profil kartam",
            f"👤 <b>{full_name}</b>{username_line}\n✨ <i>Soatcha foydalanuvchisi</i>",
            "Ismingiz va username bilan ixcham profil kartasi",
        ))

    if not term or any(word in term for word in ("wordle", "soz", "so‘z", "oyin", "o‘yin")):
        timezone_name = (row or {}).get("timezone") or "Asia/Tashkent"
        today = _wordle_day()
        progress = await get_wordle_progress(user.id, today)
        guesses = progress.get("guesses") or []
        status = progress.get("status") or "playing"
        grid = _wordle_grid(guesses, today)
        app_url = MINIAPP_URL if MINIAPP_URL.startswith("https://") else ""
        if status == "won":
            heading = "🎉 Bugungi Wordle — yutdim!"
        elif status == "lost":
            heading = "🧩 Bugungi Wordle — keyingi safar omad!"
        else:
            heading = "🧩 Bugungi Soatcha Wordle"
        body = f"<b>{heading}</b>\n"
        if grid:
            body += f"{grid}\n"
        body += f"Urinishlar: {len(guesses)}/6"
        if app_url:
            body += f"\n\n<a href=\"{html.escape(app_url, quote=True)}\">Soatcha Mini App’da o‘ynash</a>"
        else:
            body += "\n\nSoatcha Mini App’da o‘ynang."
        results.append(_article(
            "soatcha-wordle",
            heading,
            body,
            "Bugungi o‘yin natijangizni do‘stlaringiz bilan ulashing",
        ))

    if not term or any(word in term for word in ("tilak", "tabrik", "salom", "rahmat")):
        for key, message in QUICK_MESSAGES:
            if term and not any(word in term for word in (key, "tilak", "tabrik", "salom", "rahmat")):
                continue
            results.append(_article(
                f"quick-{key}",
                message[:48],
                html.escape(message),
                "Bir bosishda chatga yuboriladigan tayyor xabar",
            ))

    if not term or any(word in term for word in ("band", "busy", "autoreply", "auto reply")):
        row = row or await get_settings(user.id)
        message = str(row.get("auto_reply_message") or "Salom! Hozir bandman. Imkon topishim bilan javob yozaman.")
        results.append(_article(
            "soatcha-busy",
            "⏳ Hozir bandman",
            f"⏳ {html.escape(message)}",
            "O‘zingizning Auto Reply xabaringizni ulashing",
        ))

    if not results:
        results = [
            _article("soatcha-time", "🕒 Hozirgi vaqt", "🕒 Soatcha bilan hozirgi vaqtni ulashing.", "Vaqt"),
            _article("soatcha-profile", "👤 Profil kartam", "👤 Soatcha foydalanuvchisi", "Profil kartasi"),
            *[
                _article(f"quick-{key}", message[:48], html.escape(message), "Tayyor xabar")
                for key, message in QUICK_MESSAGES[:2]
            ],
        ]
    return results[:20]


@router.inline_query()
async def inline_query_handler(query: InlineQuery):
    try:
        if await is_user_banned(query.from_user.id):
            return await query.answer([], cache_time=1, is_personal=True)
        results = await _build_results(query)
        await query.answer(results, cache_time=10, is_personal=True)
    except Exception:
        log.exception("Soatcha inline query failed for user %s", query.from_user.id)
        await query.answer([], cache_time=1, is_personal=True)
