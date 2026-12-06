"""Stateless, read-only Model Context Protocol endpoint for Soatcha.

Transport: MCP Streamable HTTP JSON-RPC over POST /mcp.
User-specific tools require a valid Telegram Mini App initData value in
X-Telegram-Init-Data. No Telegram session secrets are ever exposed.
"""
import json
import logging

from aiohttp import web

from miniapp import validate_init_data
from db import (
    get_settings,
    auto_reply_stats,
    is_user_banned,
    get_wordle_progress,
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
        "description": "Get the authenticated Telegram user's basic Soatcha profile. Requires X-Telegram-Init-Data.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_my_settings",
        "description": "Read the authenticated user's Soatcha clock, bio and auto-reply preferences. Requires X-Telegram-Init-Data.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_clock",
        "description": "Read the authenticated user's clock settings. Requires X-Telegram-Init-Data.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_auto_reply",
        "description": "Read the authenticated user's auto-reply configuration. Requires X-Telegram-Init-Data.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_auto_reply_stats",
        "description": "Read auto-reply usage totals for the authenticated user. Requires X-Telegram-Init-Data.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "soatcha_get_wordle_progress",
        "description": "Read today's Soatcha Wordle progress for the authenticated user. Requires X-Telegram-Init-Data.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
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
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    user = validate_init_data(init_data, request.app.get("bot_token", ""))
    if await is_user_banned(int(user["id"])):
        raise PermissionError("Ushbu xizmatdan foydalanishingiz cheklangan.")
    return user


async def _call_tool(name, arguments, request):
    if arguments:
        raise ValueError("This tool does not accept arguments.")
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

    user = await _authenticated_user(request)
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


async def mcp_post(request):
    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return web.json_response(_rpc_error(None, -32700, "Parse error"), status=400)

    if not isinstance(payload, dict):
        return web.json_response(_rpc_error(None, -32600, "Invalid Request"), status=400)

    method = payload.get("method")
    request_id = payload.get("id")
    params = payload.get("params") or {}
    if not isinstance(params, dict):
        return web.json_response(_rpc_error(request_id, -32602, "Invalid params"), status=400)

    if method == "initialize":
        requested = params.get("protocolVersion", PROTOCOL_VERSION)
        version = requested if requested in (PROTOCOL_VERSION, "2024-11-05") else PROTOCOL_VERSION
        return web.json_response(_rpc_result(request_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": "Soatcha MCP is read-only. User tools require X-Telegram-Init-Data with fresh Telegram.WebApp.initData. Use soatcha_api_info without authentication.",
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
            return web.json_response(_rpc_result(request_id, _tool_result({"error": exc.text or "Authentication failed."}, True)))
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
    return web.json_response({
        "name": SERVER_INFO["name"],
        "version": SERVER_INFO["version"],
        "transport": "MCP Streamable HTTP",
        "endpoint": "/mcp",
        "method": "POST",
        "protocol_version": PROTOCOL_VERSION,
        "documentation": "/api/docs",
    })


def setup_mcp_routes(app):
    app.router.add_post("/mcp", mcp_post)
    app.router.add_get("/mcp", mcp_get)
