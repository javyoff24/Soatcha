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
        "authentication": "Telegram Mini App initData or per-user API key",
        "auth_header": "X-Telegram-Init-Data or Authorization: Bearer <API_KEY>",
        "endpoints": [
            "GET /me", "GET /settings", "PATCH /settings",
            "GET /clock", "PATCH /clock",
            "GET /auto-reply", "PATCH /auto-reply",
            "GET /auto-reply/stats", "GET /bio", "PATCH /bio",
            "GET /wordle", "POST /wordle/guess", "GET/POST /keys", "DELETE /keys/{key_id}",
        ],
    })



def api_docs(request):
    """Serve the interactive Swagger UI for the versioned API."""
    html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="theme-color" content="#111827">
  <title>Soatcha API — Documentation</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui.css">
  <style>
    :root{color-scheme:light}
    *{box-sizing:border-box}
    body{margin:0;background:#f7f8fa;color:#111827;font-family:Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif}
    .top{background:#111827;color:#fff;padding:28px max(22px,calc((100vw - 1120px)/2))}
    .brand{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:#a5b4fc;font-weight:700}
    h1{font-size:clamp(27px,4vw,40px);margin:10px 0 8px;letter-spacing:-.04em}
    .sub{color:#cbd5e1;margin:0;line-height:1.6}
    .meta{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}
    .pill{border:1px solid #475569;border-radius:999px;padding:6px 11px;font-size:12px;color:#e2e8f0}
    main{max-width:1120px;margin:24px auto;padding:0 16px 40px}
    .notice{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:14px 16px;margin-bottom:18px;font-size:14px;line-height:1.6}
    .notice strong{display:block;margin-bottom:3px}
    .notice code{background:#f1f5f9;padding:2px 5px;border-radius:5px}
    #swagger-ui{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:8px 14px 18px;overflow:hidden}
    .swagger-ui .topbar{display:none}
    .swagger-ui .info{margin:22px 0}
    .swagger-ui .scheme-container{background:#f8fafc;box-shadow:none;border-radius:8px}
    footer{text-align:center;color:#64748b;font-size:12px;padding:18px}
    @media(max-width:600px){.top{padding:24px 18px}main{padding:0 10px 28px}.swagger-ui{font-size:12px}.swagger-ui .opblock .opblock-summary{padding:8px}}
  </style>
</head>
<body>
  <header class="top">
    <div class="brand">SOATCHA DEVELOPER</div>
    <h1>Soatcha API</h1>
    <p class="sub">Soatcha profilingiz, soat, bio, auto-reply va Wordle funksiyalarini REST API orqali boshqaring.</p>
    <div class="meta"><span class="pill">REST API</span><span class="pill">v1.0.0</span><span class="pill">JSON over HTTPS</span><span class="pill"><a style="color:white" href="/mcp/docs">MCP docs ↗</a></span></div>
  </header>
  <main>
    <section class="notice">
      <strong>Authentication</strong>
      Protected endpoints accept either the raw Telegram Mini App <code>initData</code> in
      <code>X-Telegram-Init-Data</code> or a Soatcha API key in <code>Authorization: Bearer</code>.
      Create a key by sending /apikey to the Soatcha bot in a private chat; manage keys with /apikeys. Key-management REST endpoints still require Telegram initData.
      Use <code>Telegram.WebApp.initData</code>, never <code>initDataUnsafe</code>.
      Public schema: <code>/api/v1/openapi.json</code>.
    </section>
    <div id="swagger-ui"></div>
    <footer>Soatcha API · <a href="/mcp/docs">MCP documentation</a></footer>
  </main>
  <script src="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"></script>
  <script>
    window.addEventListener("load", function () {
      window.ui = SwaggerUIBundle({
        url: "/api/v1/openapi.json",
        dom_id: "#swagger-ui",
        deepLinking: true,
        displayRequestDuration: true,
        filter: true,
        docExpansion: "list",
        persistAuthorization: false,
        tryItOutEnabled: true,
        supportedSubmitMethods: ["get", "post", "patch", "put", "delete"]
      });
    });
  </script>
</body>
</html>"""
    return web.Response(
        text=html,
        content_type="text/html",
        headers={"Cache-Control": "public, max-age=300"},
    )


def api_openapi(request):
    spec = {
        "openapi": "3.1.0",
        "info": {
            "title": "Soatcha API",
            "version": API_VERSION,
            "description": "Soatcha REST API. Protected routes accept either Telegram.WebApp.initData in X-Telegram-Init-Data or a scoped Soatcha API key in Authorization: Bearer. API key management always requires Telegram initData. See /mcp/docs for MCP integration.",
        },
        "servers": [{"url": "https://soatcha.onrender.com/api/v1"}],
        "components": {"securitySchemes": {
            "TelegramMiniApp": {
                "type": "apiKey", "in": "header",
                "name": "X-Telegram-Init-Data",
                "description": "Raw Telegram.WebApp.initData string. Never trust initDataUnsafe. Required for API key management.",
            },
            "SoatchaApiKey": {
                "type": "http", "scheme": "bearer",
                "bearerFormat": "Soatcha API key",
                "description": "Per-user key created through the Soatcha bot's private /apikey command. Scope read/write is enforced server-side."
            }
        }},
        "security": [{"TelegramMiniApp": []}, {"SoatchaApiKey": []}],
        "paths": {
            "/keys": {
                "get": {"summary":"List your API keys (Telegram Mini App auth required)","security":[{"TelegramMiniApp":[]}],"responses":{"200":{"description":"API keys; secrets are never returned"}}},
                "post": {"summary":"Create an API key (secret shown once; Telegram Mini App auth required)","security":[{"TelegramMiniApp":[]}],"responses":{"201":{"description":"New key and one-time secret"}}}
            },
            "/keys/{key_id}": {"delete":{"summary":"Revoke your API key (Telegram Mini App auth required)","security":[{"TelegramMiniApp":[]}],"parameters":[{"name":"key_id","in":"path","required":True,"schema":{"type":"integer"}}],"responses":{"200":{"description":"Revoked"}}}},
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
            "/bio": {
                "get": {"summary": "Get bio settings and templates", "responses": {"200": {"description": "Bio settings"}}},
                "patch": {"summary": "Update bio settings and templates", "responses": {"200": {"description": "Updated bio settings"}, "400": {"description": "Validation error"}}}
            },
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
    # request.json() consumes and caches the original body. The shared Mini App
    # validator reads it again, so restore the validated object for that pass.
    request._read_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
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


async def api_bio(request):
    row = await get_settings(int(request["tg_user"]["id"]))
    return _ok({
        "enabled": bool(row.get("bio_enabled")),
        "text": row.get("bio_text") or "",
        "font": row.get("bio_font") or "plain",
        "templates": _json_list(row.get("bio_templates")),
    })


async def api_patch_bio(request):
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error("Request body must be valid JSON.")
    if not isinstance(body, dict) or not body or set(body) - {"bio_text","bio_enabled","bio_font","bio_templates"}:
        return _error("Provide valid bio settings only.")
    request._read_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    return await _save_using_existing_validation(request)


async def api_auto_reply_stats(request):
    stats = await auto_reply_stats(int(request["tg_user"]["id"]))
    return _ok({
        "total_replies": int(stats.get("total") or 0),
        "unique_people": int(stats.get("people") or 0),
    })


async def api_keys_list(request):
    from api_keys import list_api_keys
    return _ok(await list_api_keys(int(request["tg_user"]["id"])))

async def api_keys_create(request):
    from api_keys import create_api_key
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("JSON object kutilmoqda.")
        result = await create_api_key(
            int(request["tg_user"]["id"]),
            body.get("name", "My integration"),
            body.get("scopes", ["read", "write"]),
            body.get("expires_in_days", 90),
        )
        return _ok(result, 201)
    except (ValueError, TypeError) as exc:
        return _error(str(exc))

async def api_keys_revoke(request):
    from api_keys import revoke_api_key
    try:
        key_id = int(request.match_info["key_id"])
    except (ValueError, KeyError):
        return _error("Kalit ID noto‘g‘ri.")
    if not await revoke_api_key(int(request["tg_user"]["id"]), key_id):
        return _error("Kalit topilmadi yoki allaqachon bekor qilingan.", 404, "NOT_FOUND")
    return _ok({"revoked": True, "id": key_id})


def setup_api_v1_routes(app):
    from miniapp import miniapp_wordle, miniapp_wordle_guess

    app.router.add_get("/api/v1", api_index)
    app.router.add_get("/api/v1/keys", api_keys_list)
    app.router.add_post("/api/v1/keys", api_keys_create)
    app.router.add_delete("/api/v1/keys/{key_id}", api_keys_revoke)
    app.router.add_get("/api/v1/", api_index)
    app.router.add_get("/api/v1/openapi.json", api_openapi)
    app.router.add_get("/api/docs", api_docs)
    app.router.add_get("/api/v1/me", api_me)
    app.router.add_get("/api/v1/settings", api_settings)
    app.router.add_patch("/api/v1/settings", api_patch_settings)
    app.router.add_get("/api/v1/clock", api_clock)
    app.router.add_patch("/api/v1/clock", api_patch_clock)
    app.router.add_get("/api/v1/auto-reply", api_auto_reply)
    app.router.add_patch("/api/v1/auto-reply", api_patch_auto_reply)
    app.router.add_get("/api/v1/auto-reply/stats", api_auto_reply_stats)
    app.router.add_get("/api/v1/bio", api_bio)
    app.router.add_patch("/api/v1/bio", api_patch_bio)
    app.router.add_get("/api/v1/wordle", miniapp_wordle)
    app.router.add_post("/api/v1/wordle/guess", miniapp_wordle_guess)
