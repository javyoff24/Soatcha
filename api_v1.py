"""Versioned Soatcha REST API.

User endpoints authenticate Telegram Mini App initData through the shared
middleware in miniapp.py. Never return Telegram/Telethon session data.
"""
import json
import logging

from aiohttp import web

from db import get_settings, auto_reply_stats, update_telegram_profile

log = logging.getLogger(__name__)
API_VERSION = "1.0.0"


def _json_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except (TypeError, ValueError):
            return []
    return []


def _ok(data, status=200):
    return web.json_response(
        {"success": True, "data": data, "meta": {"version": API_VERSION}},
        status=status,
        headers={"Cache-Control": "no-store"},
    )


def _error(message, status=400, code="BAD_REQUEST"):
    return web.json_response(
        {"success": False, "error": {"code": code, "message": str(message)}},
        status=status,
        headers={"Cache-Control": "no-store"},
    )


def api_index(request):
    return _ok({
        "name": "Soatcha API",
        "version": API_VERSION,
        "base_url": "https://soatcha.onrender.com/api/v1",
        "documentation": "/api/v1/openapi.json",
        "authentication": "Telegram Mini App initData",
        "auth_header": "X-Telegram-Init-Data",
        "endpoints": [
            "GET /me", "GET /settings", "PATCH /settings",
            "GET /clock", "PATCH /clock",
            "GET /auto-reply", "PATCH /auto-reply",
            "GET /auto-reply/stats", "GET /wordle", "POST /wordle/guess",
        ],
    })


def api_openapi(request):
    spec = {
        "openapi": "3.1.0",
        "info": {
            "title": "Soatcha API",
            "version": API_VERSION,
            "description": "Soatcha Telegram Mini App API. User routes require valid Telegram initData.",
        },
        "servers": [{"url": "https://soatcha.onrender.com/api/v1"}],
        "components": {"securitySchemes": {
            "TelegramMiniApp": {
                "type": "apiKey", "in": "header",
                "name": "X-Telegram-Init-Data",
                "description": "Raw Telegram.WebApp.initData string. Never trust initDataUnsafe.",
            }
        }},
        "security": [{"TelegramMiniApp": []}],
        "paths": {
            "/me": {"get": {"summary": "Get authenticated Telegram profile", "responses": {"200": {"description": "Profile"}}}},
            "/settings": {
                "get": {"summary": "Get personal Soatcha settings", "responses": {"200": {"description": "Settings"}}},
                "patch": {"summary": "Update personal settings", "responses": {"200": {"description": "Updated settings"}, "400": {"description": "Validation error"}}},
            },
            "/clock": {
                "get": {"summary": "Get clock settings", "responses": {"200": {"description": "Clock settings"}}},
                "patch": {"summary": "Update clock settings", "responses": {"200": {"description": "Updated clock"}}},
            },
            "/auto-reply": {
                "get": {"summary": "Get auto-reply settings", "responses": {"200": {"description": "Auto-reply settings"}}},
                "patch": {"summary": "Update auto-reply settings", "responses": {"200": {"description": "Updated auto-reply"}}},
            },
            "/auto-reply/stats": {"get": {"summary": "Get auto-reply statistics", "responses": {"200": {"description": "Statistics"}}}},
            "/wordle": {"get": {"summary": "Get today's word puzzle progress", "responses": {"200": {"description": "Puzzle progress"}}}},
            "/wordle/guess": {"post": {"summary": "Submit a word puzzle guess", "responses": {"200": {"description": "Updated puzzle"}, "400": {"description": "Invalid guess"}}}},
        },
    }
    return web.json_response(spec, headers={"Cache-Control": "public, max-age=300"})


async def api_me(request):
    user = request["tg_user"]
    uid = int(user["id"])
    await update_telegram_profile(
        uid, user.get("first_name"), user.get("last_name"), user.get("username")
    )
    row = await get_settings(uid)
    created_at = row.get("created_at")
    return _ok({
        "id": uid,
        "first_name": user.get("first_name") or "",
        "last_name": user.get("last_name") or "",
        "username": user.get("username") or "",
        "language_code": user.get("language_code") or "",
        "is_premium": bool(user.get("is_premium", False)),
        "connected": bool(row.get("session")),
        "created_at": created_at.isoformat() if created_at else None,
    })


async def api_settings(request):
    from miniapp import _serialize
    user = request["tg_user"]
    row = await get_settings(int(user["id"]))
    return _ok(_serialize(row, user))


async def _save_using_existing_validation(request):
    from miniapp import miniapp_save_settings

    response = await miniapp_save_settings(request)
    try:
        payload = json.loads(response.body.decode("utf-8"))
    except (AttributeError, UnicodeDecodeError, json.JSONDecodeError):
        payload = {"message": "Settings request completed."}
    if response.status >= 400:
        message = payload.get("error", "Settings could not be saved.") if isinstance(payload, dict) else "Settings could not be saved."
        code = "VALIDATION_ERROR" if response.status == 400 else "INTERNAL_ERROR"
        return _error(message, response.status, code)
    return _ok(payload)


async def api_patch_settings(request):
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error("Request body must be valid JSON.")
    if not isinstance(body, dict):
        return _error("Request body must be a JSON object.")
    if len(body) > 32:
        return _error("Too many settings in one request.")
    return await _save_using_existing_validation(request)


async def api_clock(request):
    row = await get_settings(int(request["tg_user"]["id"]))
    return _ok({
        "enabled": bool(row.get("clock_enabled")),
        "timezone": row.get("timezone") or "Asia/Tashkent",
        "separator": row.get("separator") or "|",
        "font": row.get("font_name") or "plain",
    })


async def api_patch_clock(request):
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error("Request body must be valid JSON.")
    allowed = {"clock_enabled", "timezone", "separator", "font_name", "restore_name"}
    if not isinstance(body, dict) or not body:
        return _error("Provide at least one clock setting.")
    if set(body) - allowed:
        return _error("This endpoint only accepts clock settings.")
    if "clock_enabled" in body and not isinstance(body["clock_enabled"], bool):
        return _error("clock_enabled must be true or false.")
    request._read_bytes = json.dumps(body).encode("utf-8")
    return await _save_using_existing_validation(request)


async def api_auto_reply(request):
    row = await get_settings(int(request["tg_user"]["id"]))
    return _ok({
        "enabled": bool(row.get("auto_reply_enabled")),
        "mode": row.get("auto_reply_mode") or "both",
        "away": bool(row.get("auto_reply_away")),
        "message": row.get("auto_reply_message") or "",
        "start": row.get("auto_reply_start") or "22:00",
        "end": row.get("auto_reply_end") or "08:00",
        "cooldown_hours": int(row.get("auto_reply_cooldown_hours") or 0),
        "ignore_contacts": bool(row.get("auto_reply_ignore_contacts")),
        "exceptions": _json_list(row.get("auto_reply_exceptions")),
        "rules": _json_list(row.get("auto_reply_rules")),
    })


async def api_patch_auto_reply(request):
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error("Request body must be valid JSON.")
    allowed = {
        "auto_reply_enabled", "auto_reply_mode", "auto_reply_away",
        "auto_reply_message", "auto_reply_start", "auto_reply_end",
        "auto_reply_cooldown_hours", "auto_reply_ignore_contacts",
        "auto_reply_exceptions", "auto_reply_rules",
    }
    if not isinstance(body, dict) or not body:
        return _error("Provide at least one auto-reply setting.")
    if set(body) - allowed:
        return _error("This endpoint only accepts auto-reply settings.")
    for key in ("auto_reply_enabled", "auto_reply_away", "auto_reply_ignore_contacts"):
        if key in body and not isinstance(body[key], bool):
            return _error(f"{key} must be true or false.")
    request._read_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    return await _save_using_existing_validation(request)


async def api_auto_reply_stats(request):
    stats = await auto_reply_stats(int(request["tg_user"]["id"]))
    return _ok({
        "total_replies": int(stats.get("total") or 0),
        "unique_people": int(stats.get("people") or 0),
    })


def setup_api_v1_routes(app):
    from miniapp import miniapp_wordle, miniapp_wordle_guess

    app.router.add_get("/api/v1", api_index)
    app.router.add_get("/api/v1/", api_index)
    app.router.add_get("/api/v1/openapi.json", api_openapi)
    app.router.add_get("/api/v1/me", api_me)
    app.router.add_get("/api/v1/settings", api_settings)
    app.router.add_patch("/api/v1/settings", api_patch_settings)
    app.router.add_get("/api/v1/clock", api_clock)
    app.router.add_patch("/api/v1/clock", api_patch_clock)
    app.router.add_get("/api/v1/auto-reply", api_auto_reply)
    app.router.add_patch("/api/v1/auto-reply", api_patch_auto_reply)
    app.router.add_get("/api/v1/auto-reply/stats", api_auto_reply_stats)
    app.router.add_get("/api/v1/wordle", miniapp_wordle)
    app.router.add_post("/api/v1/wordle/guess", miniapp_wordle_guess)
