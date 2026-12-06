import json
import logging
import re
import unicodedata
from datetime import datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from telethon import events
from telethon.tl.types import UserStatusOffline
from telethon.errors import FloodWaitError, RPCError

from db import get_settings, claim_auto_reply_slot, record_auto_reply

log = logging.getLogger(__name__)


async def _owner_is_online(client):
    """Return True when Telegram explicitly reports the account as online.

    Unknown status is treated as online (fail closed), so Auto Reply never
    sends an unwanted away message when Telegram presence cannot be checked.
    Cache briefly to avoid an API request for every incoming message.
    """
    import time as _time

    now = _time.monotonic()
    cached_at = getattr(client, "_soatcha_presence_checked_at", 0)
    if now - cached_at < 1:
        return bool(getattr(client, "_soatcha_owner_online", True))
    try:
        me = await client.get_me()
        status = getattr(me, "status", None)
        # Only an explicit UserStatusOffline is safe evidence that the owner
        # is offline. "Recently"/"Last week"/hidden status is ambiguous and
        # must fail closed to avoid sending while the owner is actually online.
        online = not isinstance(status, UserStatusOffline)
        client._soatcha_owner_online = online
        client._soatcha_presence_checked_at = now
        return online
    except Exception:
        log.warning("Could not verify Telegram presence; suppressing Auto Reply", exc_info=True)
        client._soatcha_owner_online = True
        client._soatcha_presence_checked_at = now
        return True


def _inside_schedule(now, start_text, end_text):
    try:
        start = time.fromisoformat(str(start_text))
        end = time.fromisoformat(str(end_text))
    except (TypeError, ValueError):
        log.warning("Invalid Auto Reply schedule: %r - %r", start_text, end_text)
        return False

    current = now.time().replace(tzinfo=None)
    if start == end:
        return False
    if start < end:
        return start <= current < end
    return current >= start or current < end


def _active(row):
    mode = row.get("auto_reply_mode", "both")
    away = bool(row.get("auto_reply_away"))
    try:
        timezone = ZoneInfo(row.get("timezone") or "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Asia/Tashkent")

    scheduled = _inside_schedule(
        datetime.now(timezone),
        row.get("auto_reply_start", "22:00"),
        row.get("auto_reply_end", "08:00"),
    )
    if mode == "always":
        return True
    if mode == "manual":
        return away
    if mode == "schedule":
        return scheduled
    return away or scheduled


def _normalize(value):
    value = unicodedata.normalize("NFKC", str(value or "")).casefold()
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def _choose_response(row, incoming):
    fallback = (row.get("auto_reply_message") or
                "Salom! Hozir bandman. Imkon topishim bilan javob yozaman.").strip()
    try:
        rules = json.loads(row.get("auto_reply_rules") or "[]")
    except (TypeError, ValueError):
        log.warning("Invalid Auto Reply rules JSON; using default response")
        return fallback

    message = _normalize(incoming)
    for rule in rules if isinstance(rules, list) else []:
        if not isinstance(rule, dict):
            continue
        keywords = rule.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [keywords]
        for keyword in keywords if isinstance(keywords, list) else []:
            phrase = _normalize(keyword)
            if phrase and re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", message):
                reply = str(rule.get("reply") or "").strip()
                if reply:
                    return reply
    return fallback


def _matches_exception(sender, exceptions):
    username = (getattr(sender, "username", None) or "").casefold().lstrip("@")
    sender_id = str(getattr(sender, "id", ""))
    for item in exceptions if isinstance(exceptions, list) else []:
        value = str(item).strip().casefold().lstrip("@")
        if value and (value == sender_id or value == username):
            return True
    return False


async def attach_auto_reply(client, owner_id):
    if getattr(client, "_soatcha_auto_reply_attached", False):
        return
    client._soatcha_auto_reply_attached = True

    @client.on(events.NewMessage(incoming=True))
    async def on_private_message(event):
        if not event.is_private or event.out:
            return
        try:
            row = await get_settings(owner_id)
            if not row.get("auto_reply_enabled") or not _active(row):
                return
            if await _owner_is_online(client):
                log.debug("Auto Reply skipped: owner is online (owner=%s)", owner_id)
                return

            sender = await event.get_sender()
            if not sender or getattr(sender, "bot", False) or getattr(sender, "is_self", False):
                return
            sender_id = int(sender.id)

            if row.get("auto_reply_ignore_contacts") and getattr(sender, "contact", False):
                return
            try:
                exceptions = json.loads(row.get("auto_reply_exceptions") or "[]")
            except (TypeError, ValueError):
                exceptions = []
                log.warning("Invalid Auto Reply exceptions for owner=%s", owner_id)
            if _matches_exception(sender, exceptions):
                return

            try:
                cooldown = int(row.get("auto_reply_cooldown_hours", 6))
            except (TypeError, ValueError):
                cooldown = 6
            cooldown = max(0, min(168, cooldown))

            response = _choose_response(row, event.raw_text or "")
            if not response:
                log.warning("Auto Reply text is empty: owner=%s sender=%s", owner_id, sender_id)
                return

            # Claim only after all skip checks, including live presence.
            if not await claim_auto_reply_slot(owner_id, sender_id, cooldown):
                return

            await event.respond(response[:4000])
            await record_auto_reply(owner_id, sender_id)
            log.info("Auto Reply sent: owner=%s sender=%s", owner_id, sender_id)

        except FloodWaitError as exc:
            log.warning("Telegram FloodWait: owner=%s wait=%s", owner_id, exc.seconds)
        except RPCError as exc:
            log.warning("Telegram rejected Auto Reply: owner=%s error=%s", owner_id, type(exc).__name__)
        except Exception:
            log.exception("Auto Reply handler failed for owner_id=%s", owner_id)
