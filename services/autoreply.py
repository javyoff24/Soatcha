import asyncio
import json
import logging
import re
import time as monotonic_time
import unicodedata
from datetime import datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from telethon import events
from telethon.errors import FloodWaitError, RPCError
from telethon.tl.types import UserStatusOffline

from db import (
    get_settings,
    claim_auto_reply_slot,
    record_auto_reply,
    release_auto_reply_slot,
)

log = logging.getLogger(__name__)

# A short quiet period groups consecutive messages from one person into a
# single reply. The hard limit prevents a continuous stream from delaying
# the response forever.
QUIET_SECONDS = 1.5
MAX_BATCH_SECONDS = 6
MAX_BATCH_MESSAGES = 20
MAX_BATCH_CHARS = 12000


async def _owner_is_online(client, force=False):
    """Only an explicit Telegram offline status permits an away reply.

    Telegram may hide presence or return a coarse status. Those cases are
    deliberately treated as online/unknown (fail closed), never as offline.
    """
    now = monotonic_time.monotonic()
    cached_at = getattr(client, "_soatcha_presence_checked_at", 0.0)
    if not force and now - cached_at < 2:
        return bool(getattr(client, "_soatcha_owner_online", True))

    try:
        # get_me() asks Telegram for the current self user, including status.
        me = await client.get_me()
        status = getattr(me, "status", None)
        online = not isinstance(status, UserStatusOffline)
        client._soatcha_owner_online = online
        client._soatcha_presence_checked_at = now
        if not online:
            log.debug("Telegram explicitly reports owner offline")
        else:
            log.debug("Auto Reply suppressed: Telegram presence is online/unknown")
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


def _active(row, now=None):
    mode = row.get("auto_reply_mode", "both")
    away = bool(row.get("auto_reply_away"))
    try:
        timezone = ZoneInfo(row.get("timezone") or "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Asia/Tashkent")

    now = now or datetime.now(timezone)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone)
    else:
        now = now.astimezone(timezone)

    scheduled = _inside_schedule(
        now,
        row.get("auto_reply_start", "22:00"),
        row.get("auto_reply_end", "08:00"),
    )
    if mode == "always":
        return True
    if mode == "manual":
        return away
    if mode == "schedule":
        return scheduled
    if mode == "both":
        return away or scheduled
    return False


def _normalize(value):
    value = unicodedata.normalize("NFKC", str(value or "")).casefold()
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def _choose_response(row, incoming):
    fallback = (
        row.get("auto_reply_message")
        or "Salom! Hozir bandman. Imkon topishim bilan javob yozaman."
    ).strip()
    try:
        rules = json.loads(row.get("auto_reply_rules") or "[]")
    except (TypeError, ValueError):
        log.warning("Invalid Auto Reply rules JSON; using default response")
        return fallback

    message = _normalize(incoming)
    matches = []
    for rule_index, rule in enumerate(rules if isinstance(rules, list) else []):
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
                    # Prefer the most specific (longest) matching phrase.
                    matches.append((len(phrase), -rule_index, reply))
    return max(matches)[2] if matches else fallback


def _matches_exception(sender, exceptions):
    username = (getattr(sender, "username", None) or "").casefold().lstrip("@")
    sender_id = str(getattr(sender, "id", ""))
    for item in exceptions if isinstance(exceptions, list) else []:
        value = str(item).strip().casefold().lstrip("@")
        if value and (value == sender_id or value == username):
            return True
    return False


def _render_response(template, sender, row):
    """Expand optional personal placeholders without evaluating user input."""
    try:
        timezone = ZoneInfo(row.get("timezone") or "Asia/Tashkent")
    except (ZoneInfoNotFoundError, ValueError):
        timezone = ZoneInfo("Asia/Tashkent")
    values = {
        "{name}": str(getattr(sender, "first_name", None) or "do‘stim"),
        "{first_name}": str(getattr(sender, "first_name", None) or "do‘stim"),
        "{username}": ("@" + str(sender.username)) if getattr(sender, "username", None) else "",
        "{time}": datetime.now(timezone).strftime("%H:%M"),
    }
    result = str(template or "")
    for token, value in values.items():
        result = result.replace(token, value)
    return result.strip()[:4000]


def _decode_list(value, owner_id, field_name):
    try:
        result = json.loads(value or "[]")
        if isinstance(result, list):
            return result
    except (TypeError, ValueError):
        pass
    log.warning("Invalid Auto Reply %s for owner=%s", field_name, owner_id)
    return []


_SETTINGS_CACHE = {}
_SETTINGS_CACHE_TTL = 1.0


async def _cached_settings(owner_id):
    """Short per-process cache avoids a database round trip for every DM."""
    now = monotonic_time.monotonic()
    cached = _SETTINGS_CACHE.get(int(owner_id))
    if cached and now - cached[0] < _SETTINGS_CACHE_TTL:
        return cached[1]
    row = await get_settings(owner_id)
    _SETTINGS_CACHE[int(owner_id)] = (now, row)
    return row


async def _send_batch(client, owner_id, sender, state):
    sender_id = int(sender.id)
    row = await _cached_settings(owner_id)
    if not row.get("auto_reply_enabled") or not _active(row):
        return
    if await _owner_is_online(client):
        log.debug("Auto Reply skipped: owner online/unknown (owner=%s)", owner_id)
        return
    if getattr(sender, "bot", False) or getattr(sender, "is_self", False):
        return
    if row.get("auto_reply_ignore_contacts") and getattr(sender, "contact", False):
        return

    exceptions = _decode_list(row.get("auto_reply_exceptions"), owner_id, "exceptions")
    if _matches_exception(sender, exceptions):
        return

    try:
        cooldown = int(row.get("auto_reply_cooldown_hours", 6))
    except (TypeError, ValueError):
        cooldown = 6
    cooldown = max(0, min(168, cooldown))

    incoming = "\n".join(state["messages"])
    response = _choose_response(row, incoming)
    response = _render_response(response, sender, row)
    if not response:
        log.warning("Auto Reply text is empty: owner=%s sender=%s", owner_id, sender_id)
        return

    # Reserve atomically only after every skip check. A reservation has a
    # short lease and is released if Telegram rejects the send.
    if not await claim_auto_reply_slot(owner_id, sender_id, cooldown):
        log.debug("Auto Reply cooldown active: owner=%s sender=%s", owner_id, sender_id)
        return

    sent = False
    try:
        await state["event"].respond(response)
        sent = True
        await record_auto_reply(owner_id, sender_id)
        log.info("Auto Reply sent: owner=%s sender=%s messages=%s", owner_id, sender_id, len(state["messages"]))
    except FloodWaitError as exc:
        log.warning("Telegram FloodWait: owner=%s wait=%s", owner_id, exc.seconds)
    except RPCError as exc:
        log.warning("Telegram rejected Auto Reply: owner=%s error=%s", owner_id, type(exc).__name__)
    except Exception:
        log.exception("Auto Reply send failed: owner=%s sender=%s", owner_id, sender_id)
    finally:
        if not sent:
            try:
                await release_auto_reply_slot(owner_id, sender_id)
            except Exception:
                log.exception("Could not release failed Auto Reply reservation: owner=%s sender=%s", owner_id, sender_id)


async def _flush_pending(client, owner_id, sender_id, state):
    pending = getattr(client, "_soatcha_auto_reply_pending", {})
    try:
        while True:
            quiet_for = monotonic_time.monotonic() - state["last_seen"]
            total_for = monotonic_time.monotonic() - state["first_seen"]
            quiet_left = QUIET_SECONDS - quiet_for
            max_left = MAX_BATCH_SECONDS - total_for
            if quiet_left <= 0 or max_left <= 0:
                break
            await asyncio.sleep(min(quiet_left, max_left))

        if pending.get(sender_id) is not state:
            return
        pending.pop(sender_id, None)
        await _send_batch(client, owner_id, state["sender"], state)
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("Auto Reply batch failed: owner=%s sender=%s", owner_id, sender_id)
    finally:
        if pending.get(sender_id) is state:
            pending.pop(sender_id, None)


async def attach_auto_reply(client, owner_id):
    if getattr(client, "_soatcha_auto_reply_attached", False):
        return
    client._soatcha_auto_reply_attached = True
    pending = getattr(client, "_soatcha_auto_reply_pending", None)
    if pending is None:
        pending = {}
        client._soatcha_auto_reply_pending = pending

    @client.on(events.NewMessage(incoming=True))
    async def on_private_message(event):
        if not event.is_private or event.out:
            return
        try:
            row = await _cached_settings(owner_id)
            if not row.get("auto_reply_enabled") or not _active(row):
                return

            sender = await event.get_sender()
            if not sender or getattr(sender, "bot", False) or getattr(sender, "is_self", False):
                return
            if row.get("auto_reply_ignore_contacts") and getattr(sender, "contact", False):
                return
            exceptions = _decode_list(row.get("auto_reply_exceptions"), owner_id, "exceptions")
            if _matches_exception(sender, exceptions):
                return

            sender_id = int(sender.id)
            text = (event.raw_text or "").strip()
            state = pending.get(sender_id)
            now = monotonic_time.monotonic()
            if state is None:
                state = {
                    "event": event,
                    "sender": sender,
                    "messages": [],
                    "message_ids": set(),
                    "first_seen": now,
                    "last_seen": now,
                    "task": None,
                }
                pending[sender_id] = state

            message_id = getattr(event, "id", None)
            if message_id is None or message_id not in state["message_ids"]:
                if message_id is not None:
                    state["message_ids"].add(message_id)
                if text and len(state["messages"]) < MAX_BATCH_MESSAGES:
                    used = sum(len(part) for part in state["messages"])
                    remaining = MAX_BATCH_CHARS - used
                    if remaining > 0:
                        state["messages"].append(text[:min(4000, remaining)])
                state["event"] = event
                state["sender"] = sender
                state["last_seen"] = now

            if state["task"] is None or state["task"].done():
                state["task"] = asyncio.create_task(
                    _flush_pending(client, owner_id, sender_id, state)
                )
        except Exception:
            log.exception("Auto Reply event handler failed for owner_id=%s", owner_id)
