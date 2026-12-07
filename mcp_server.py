"""Soatcha Model Context Protocol endpoint with scoped read/write tools.

Transport: stateless JSON-RPC HTTP over POST /mcp. User-specific tools accept
Telegram initData or a scoped per-user Soatcha API key. Session secrets are never exposed.
"""
import json
import logging

from aiohttp import web

from miniapp import validate_init_data
from db import (
    get_settings,
    auto_reply_stats,
    is_user_banned,
    get_wordle_progress, submit_wordle_guess,
)

log = logging.getLogger(__name__)
PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "soatcha-mcp", "version": "1.0.0"}

TOOLS = [
    {
        "name": "soatcha_api_info",
        "description": "Get public Soatcha API information, base URL, docs and supported integrations.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_my_profile",
        "description": "Get the authenticated Telegram user's basic Soatcha profile. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_my_settings",
        "description": "Read the authenticated user's Soatcha clock, bio and auto-reply preferences. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_clock",
        "description": "Read the authenticated user's clock settings. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_auto_reply",
        "description": "Read the authenticated user's auto-reply configuration. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_auto_reply_stats",
        "description": "Read auto-reply usage totals for the authenticated user. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_wordle_progress",
        "description": "Read today's Wordle progress. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_bio",
        "description": "Read bio text, font, enabled state and saved templates.",
        "inputSchema": {"type":"object","properties":{},"additionalProperties":False},
    },
    {
        "name": "soatcha_update_bio",
        "description": "Update bio text, enabled state, font or templates. Writes require a key with write scope.",
        "inputSchema": {"type":"object","properties":{
            "bio_text":{"type":"string","maxLength":70},"bio_enabled":{"type":"boolean"},
            "bio_font":{"type":"string"},"bio_templates":{"type":"array","maxItems":5}
        },"additionalProperties":False},
    },
    {
        "name": "soatcha_update_clock",
        "description": "Update clock settings; only supplied fields change. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type":"object","properties":{
            "clock_enabled":{"type":"boolean"},"timezone":{"type":"string"},
            "separator":{"type":"string","enum":["|","•","—","⏰"]},
            "font_name":{"type":"string"},"restore_name":{"type":"boolean"}
        },"additionalProperties":False},
    },
    {
        "name": "soatcha_update_auto_reply",
        "description": "Update auto-reply settings; only supplied fields change. Requires a Soatcha API key (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type":"object","properties":{
            "auto_reply_enabled":{"type":"boolean"},"auto_reply_mode":{"type":"string","enum":["always","manual","schedule","both"]},
            "auto_reply_away":{"type":"boolean"},"auto_reply_message":{"type":"string","maxLength":4000},
            "auto_reply_start":{"type":"string"},"auto_reply_end":{"type":"string"},
            "auto_reply_cooldown_hours":{"type":"integer","minimum":0,"maximum":168},
            "auto_reply_ignore_contacts":{"type":"boolean"},
            "auto_reply_exceptions":{"type":"array","items":{"type":"string"},"maxItems":100},
            "auto_reply_rules":{"type":"array","maxItems":20}
        },"additionalProperties":False},
    },
    {
        "name": "soatcha_submit_wordle_guess",
        "description": "Submit a guess matching today's 3–9-letter Wordle puzzle. Requires a Soatcha API key with write scope (Bearer) or verified Telegram Mini App initData.",
        "inputSchema": {"type":"object","properties":{"guess":{"type":"string","minLength":3,"maxLength":9,"pattern":"^[a-zA-Z]{3,9}$"}},"required":["guess"],"additionalProperties":False},
    },
]


def _rpc_result(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _rpc_error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _tool_result(value, is_error=False):
    return {
        "content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, default=str)}],
        "isError": is_error,
    }


async def _authenticated_user(request):
    user = request.get("tg_user")
    if user is None:
        from api_keys import request_api_key, authenticate_api_key
        raw_key = request_api_key(request)
        if raw_key:
            user = await authenticate_api_key(raw_key)
            if not user:
                raise web.HTTPUnauthorized(text="API kalit noto‘g‘ri, muddati tugagan yoki bekor qilingan.")
        else:
            init_data = request.headers.get("X-Telegram-Init-Data", "")
            if not init_data:
                raise web.HTTPUnauthorized(
                    text="MCP shaxsiy amallari uchun Authorization: Bearer <Soatcha API key> yuboring. Kalit yaratish uchun bot bilan shaxsiy chatda /apikey buyrug‘ini yuboring; kalitlarni /apikeys orqali boshqaring."
                )
            user = validate_init_data(init_data, request.app.get("bot_token", ""))
    if await is_user_banned(int(user["id"])):
        raise PermissionError("Ushbu xizmatdan foydalanishingiz cheklangan.")
    return user


class _ToolRequest:
    def __init__(self, user, body):
        self.user, self.body = user, body
    def __getitem__(self, key):
        if key == "tg_user":
            return self.user
        raise KeyError(key)
    async def json(self):
        return self.body


async def _apply_settings(user, body):
    from miniapp import miniapp_save_settings
    response = await miniapp_save_settings(_ToolRequest(user, body))
    try:
        result = json.loads(response.body.decode("utf-8"))
    except Exception:
        result = {}
    if response.status >= 400:
        raise ValueError(result.get("error") or result.get("message") or "Settings update failed.")
    return result


async def _call_tool(name, arguments, request):
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")
    if name == "soatcha_api_info":
        return {
            "name": "Soatcha",
            "api_base_url": "https://soatcha.onrender.com/api/v1",
            "mcp_url": "https://soatcha.onrender.com/mcp",
            "documentation": "https://soatcha.onrender.com/api/docs",
            "openapi": "https://soatcha.onrender.com/api/v1/openapi.json",
            "mcp_protocol": PROTOCOL_VERSION,
            "available_tools": [item["name"] for item in TOOLS],
        }

    if name not in {item["name"] for item in TOOLS}:
        raise LookupError("Unknown tool.")
    user = await _authenticated_user(request)
    if user.get("_auth_method") == "api_key":
        from api_keys import require_scope
        require_scope(user, "write" if name in {"soatcha_update_clock","soatcha_update_auto_reply","soatcha_update_bio","soatcha_submit_wordle_guess"} else "read")
    if name == "soatcha_update_bio":
        allowed = {"bio_text","bio_enabled","bio_font","bio_templates"}
        if not arguments or set(arguments) - allowed:
            raise ValueError("Provide valid bio fields only.")
        return await _apply_settings(user, arguments)
    if name == "soatcha_update_clock":
        allowed = {"clock_enabled","timezone","separator","font_name","restore_name"}
        if not arguments or set(arguments) - allowed:
            raise ValueError("Provide valid clock fields only.")
        return await _apply_settings(user, arguments)
    if name == "soatcha_update_auto_reply":
        allowed = {"auto_reply_enabled","auto_reply_mode","auto_reply_away","auto_reply_message",
            "auto_reply_start","auto_reply_end","auto_reply_cooldown_hours","auto_reply_ignore_contacts",
            "auto_reply_exceptions","auto_reply_rules"}
        if not arguments or set(arguments) - allowed:
            raise ValueError("Provide valid auto-reply fields only.")
        return await _apply_settings(user, arguments)
    if name == "soatcha_submit_wordle_guess":
        from miniapp import _wordle_day, _wordle_answer, _wordle_payload, _validate_wordle_guess
        day = _wordle_day()
        guess = _validate_wordle_guess(arguments.get("guess"), day)
        progress = await submit_wordle_guess(int(user["id"]), day, guess, _wordle_answer(day))
        return _wordle_payload(progress, day)
    if name not in {item["name"] for item in TOOLS}:
        raise LookupError("Unknown tool.")
    uid = int(user["id"])
    row = await get_settings(uid)

    if name == "soatcha_get_my_profile":
        return {
            "telegram_id": uid,
            "first_name": user.get("first_name") or "",
            "last_name": user.get("last_name") or "",
            "username": user.get("username") or "",
            "language_code": user.get("language_code") or "",
            "is_premium": bool(user.get("is_premium", False)),
            "telegram_account_connected": bool(row.get("session")),
        }

    if name == "soatcha_get_my_settings":
        from miniapp import _serialize
        return _serialize(row, user)

    if name == "soatcha_get_bio":
        return {
            "enabled": bool(row.get("bio_enabled")),
            "text": row.get("bio_text") or "",
            "font": row.get("bio_font") or "plain",
            "templates": json.loads(row.get("bio_templates") or "[]"),
        }

    if name == "soatcha_get_clock":
        return {
            "enabled": bool(row.get("clock_enabled")),
            "timezone": row.get("timezone") or "Asia/Tashkent",
            "separator": row.get("separator") or "|",
            "font": row.get("font_name") or "plain",
        }

    if name == "soatcha_get_auto_reply":
        def parse_list(value):
            if isinstance(value, list):
                return value
            try:
                parsed = json.loads(value or "[]")
                return parsed if isinstance(parsed, list) else []
            except (TypeError, ValueError):
                return []
        return {
            "enabled": bool(row.get("auto_reply_enabled")),
            "mode": row.get("auto_reply_mode") or "both",
            "away": bool(row.get("auto_reply_away")),
            "message": row.get("auto_reply_message") or "",
            "start": row.get("auto_reply_start") or "22:00",
            "end": row.get("auto_reply_end") or "08:00",
            "cooldown_hours": int(row.get("auto_reply_cooldown_hours") or 0),
            "ignore_contacts": bool(row.get("auto_reply_ignore_contacts")),
            "exceptions": parse_list(row.get("auto_reply_exceptions")),
            "rules": parse_list(row.get("auto_reply_rules")),
        }

    if name == "soatcha_get_auto_reply_stats":
        stats = await auto_reply_stats(uid)
        return {
            "total_replies": int(stats.get("total") or 0),
            "unique_people": int(stats.get("people") or 0),
        }

    if name == "soatcha_get_wordle_progress":
        from miniapp import _wordle_day, _wordle_payload
        puzzle_date = _wordle_day()
        progress = await get_wordle_progress(uid, puzzle_date)
        return _wordle_payload(progress, puzzle_date)

    raise LookupError("Unknown tool.")


def _validate_rpc_envelope(payload):
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        raise ValueError("Invalid Request")
    method = payload.get("method")
    if not isinstance(method, str) or not method or len(method) > 128:
        raise ValueError("Invalid Request")
    request_id = payload.get("id")
    if request_id is not None and (
        isinstance(request_id, bool) or not isinstance(request_id, (str, int, float))
    ):
        raise ValueError("Invalid Request")
    if isinstance(request_id, (str, int, float)) and len(str(request_id)) > 128:
        raise ValueError("Invalid Request")
    params = payload.get("params", {})
    if not isinstance(params, dict):
        raise TypeError("Invalid params")
    return method, request_id, params


async def mcp_post(request):
    # Keep the stateless endpoint bounded; tool payloads are small JSON objects.
    if request.content_length is not None and request.content_length > 256 * 1024:
        return web.json_response(_rpc_error(None, -32600, "Request body too large."), status=413)
    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError, web.HTTPBadRequest):
        return web.json_response(_rpc_error(None, -32700, "Parse error"), status=400)

    try:
        method, request_id, params = _validate_rpc_envelope(payload)
    except TypeError:
        request_id = payload.get("id") if isinstance(payload, dict) else None
        return web.json_response(_rpc_error(request_id, -32602, "Invalid params"), status=400)
    except ValueError:
        request_id = payload.get("id") if isinstance(payload, dict) else None
        return web.json_response(_rpc_error(request_id, -32600, "Invalid Request"), status=400)

    if method == "initialize":
        requested = params.get("protocolVersion", PROTOCOL_VERSION)
        version = requested if requested in (PROTOCOL_VERSION, "2024-11-05") else PROTOCOL_VERSION
        return web.json_response(_rpc_result(request_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": "Soatcha MCP supports profile/settings reads, clock, bio and auto-reply updates, and Wordle progress/guesses. Protected tools accept Authorization: Bearer <Soatcha API key> or verified Telegram.WebApp.initData in X-Telegram-Init-Data. Create a key by sending /apikey to the Soatcha bot in a private chat; manage keys with /apikeys.",
        }))

    if method == "notifications/initialized" or method == "notifications/cancelled":
        return web.Response(status=202)

    if method == "ping":
        return web.json_response(_rpc_result(request_id, {}))

    if method == "tools/list":
        return web.json_response(_rpc_result(request_id, {"tools": TOOLS}))

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(arguments, dict):
            return web.json_response(_rpc_error(request_id, -32602, "Invalid tool arguments"), status=400)
        try:
            result = await _call_tool(name, arguments, request)
            return web.json_response(_rpc_result(request_id, _tool_result(result)))
        except web.HTTPException as exc:
            message = exc.text or "Authentication failed."
            try:
                decoded = json.loads(message)
                if isinstance(decoded, dict):
                    message = decoded.get("error") or decoded.get("message") or message
            except (TypeError, ValueError):
                pass
            return web.json_response(_rpc_result(request_id, _tool_result({"error": message}, True)))
        except PermissionError as exc:
            return web.json_response(_rpc_result(request_id, _tool_result({"error": str(exc)}, True)))
        except LookupError:
            return web.json_response(_rpc_error(request_id, -32602, "Unknown tool"))
        except ValueError as exc:
            return web.json_response(_rpc_result(request_id, _tool_result({"error": str(exc)}, True)))
        except Exception:
            log.exception("Soatcha MCP tool failed: %s", name)
            return web.json_response(_rpc_result(request_id, _tool_result({"error": "Internal MCP tool error."}, True)))

    if request_id is None:
        return web.Response(status=202)
    return web.json_response(_rpc_error(request_id, -32601, "Method not found"), status=404)


async def mcp_get(request):
    """Serve the browser portal, while keeping protocol metadata for MCP clients."""
    accept = request.headers.get("Accept", "")
    if "application/json" in accept or "text/event-stream" in accept:
        return web.json_response({
            "name": SERVER_INFO["name"],
            "version": SERVER_INFO["version"],
            "transport": "Stateless JSON-RPC over HTTP POST",
            "endpoint": "/mcp",
            "method": "POST",
            "protocol_version": PROTOCOL_VERSION,
            "documentation": "/mcp",
        })
    from pathlib import Path
    return web.FileResponse(Path(__file__).with_name("mcp_docs.html"))


async def mcp_docs(request):
    raise web.HTTPFound("/mcp")


def setup_mcp_routes(app):
    app.router.add_get("/mcp/docs", mcp_docs)
    app.router.add_post("/mcp", mcp_post)
    app.router.add_get("/mcp", mcp_get)
