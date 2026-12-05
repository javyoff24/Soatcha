import json
import logging
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from telethon import events
from db import get_settings, get_auto_reply_log, record_auto_reply

log = logging.getLogger(__name__)

def _inside_schedule(now, start_text, end_text):
    try:
        start = time.fromisoformat(start_text)
        end = time.fromisoformat(end_text)
    except (TypeError, ValueError):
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
    scheduled = _inside_schedule(
        datetime.now(ZoneInfo(row.get("timezone") or "Asia/Tashkent")),
        row.get("auto_reply_start", "22:00"),
        row.get("auto_reply_end", "08:00"),
    )
    if mode == "manual":
        return away
    if mode == "schedule":
        return scheduled
    return away or scheduled

async def attach_auto_reply(client, owner_id):
    if getattr(client, "_soatcha_auto_reply_attached", False):
        return
    client._soatcha_auto_reply_attached = True

    @client.on(events.NewMessage(incoming=True))
    async def on_private_message(event):
        if not event.is_private:
            return
        try:
            row = await get_settings(owner_id)
            if not row.get("auto_reply_enabled") or not _active(row):
                return
            sender = await event.get_sender()
            if not sender or getattr(sender, "bot", False):
                return
            sender_id = int(sender.id)
            if row.get("auto_reply_ignore_contacts") and getattr(sender, "contact", False):
                return
            exceptions = json.loads(row.get("auto_reply_exceptions") or "[]")
            handles = {str(sender_id), (getattr(sender, "username", None) or "").lower()}
            if any(str(x).strip().lstrip("@").lower() in handles for x in exceptions):
                return
            previous = await get_auto_reply_log(owner_id, sender_id)
            cooldown = max(0, min(168, int(row.get("auto_reply_cooldown_hours") or 0)))
            if previous and cooldown:
                now = datetime.now(previous["last_sent_at"].tzinfo)
                if now - previous["last_sent_at"] < timedelta(hours=cooldown):
                    return
            incoming = (event.raw_text or "").strip().lower()
            response = row.get("auto_reply_message") or "Hozir bandman. Keyinroq javob beraman."
            rules = json.loads(row.get("auto_reply_rules") or "[]")
            for rule in rules:
                words = [str(x).strip().lower() for x in rule.get("keywords", []) if str(x).strip()]
                if words and any(word in incoming for word in words):
                    response = str(rule.get("reply") or response)
                    break
            if response.strip():
                await event.respond(response[:4000])
                await record_auto_reply(owner_id, sender_id)
                log.info("Auto reply sent: owner=%s sender=%s", owner_id, sender_id)
        except Exception:
            log.exception("Auto reply handler failed for owner_id=%s", owner_id)
