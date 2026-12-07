"""Per-user API keys for Soatcha REST and MCP access."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from aiohttp import web
from db import _db

SCOPES = {"read", "write"}
_PREFIX = "sct_"

async def _ensure_table():
    await _db().execute("""
        create table if not exists public.api_keys (
            id bigserial primary key,
            telegram_id bigint not null references public.users(telegram_id) on delete cascade,
            name text not null,
            key_prefix text not null,
            key_hash text not null unique,
            scopes text[] not null default array['read','write']::text[],
            expires_at timestamptz,
            created_at timestamptz not null default now(),
            last_used_at timestamptz,
            revoked_at timestamptz
        )
    """)
    await _db().execute("alter table public.api_keys enable row level security")
    await _db().execute("create index if not exists api_keys_owner_idx on public.api_keys(telegram_id) where revoked_at is null")

def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

async def create_api_key(user_id, name="My integration", scopes=None, expires_in_days=90):
    await _ensure_table()
    if scopes is not None and (not isinstance(scopes, (list, tuple, set)) or isinstance(scopes, str)):
        raise ValueError("Scopes ro‘yxat ko‘rinishida bo‘lishi kerak.")
    scopes = set(["read", "write"] if scopes is None else scopes)
    if not scopes or scopes - SCOPES:
        raise ValueError("Scopes faqat read va write bo‘lishi mumkin.")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
        raise ValueError("Kalit nomi 1–60 belgidan iborat bo‘lishi kerak.")
    if expires_in_days is not None and (isinstance(expires_in_days, bool) or not isinstance(expires_in_days, int) or not 1 <= expires_in_days <= 365):
        raise ValueError("Muddati 1–365 kun oralig‘ida bo‘lishi kerak.")
    token = _PREFIX + secrets.token_urlsafe(32)
    prefix = token[:12]
    expires = datetime.now(timezone.utc) + timedelta(days=expires_in_days) if expires_in_days else None
    row = await _db().fetchrow("""
        insert into public.api_keys(telegram_id,name,key_prefix,key_hash,scopes,expires_at)
        values($1,$2,$3,$4,$5,$6)
        returning id, name, key_prefix, scopes, expires_at, created_at
    """, int(user_id), name.strip(), prefix, _hash(token), sorted(scopes), expires)
    result = dict(row)
    for field in ("expires_at", "created_at"):
        if result.get(field):
            result[field] = result[field].isoformat()
    result["token"] = token
    return result

async def list_api_keys(user_id):
    await _ensure_table()
    rows = await _db().fetch("""
        select id,name,key_prefix,scopes,expires_at,created_at,last_used_at
        from public.api_keys
        where telegram_id=$1 and revoked_at is null
          and (expires_at is null or expires_at > now())
        order by created_at desc
    """, int(user_id))
    result = []
    for row in rows:
        item = dict(row)
        for field in ("expires_at", "created_at", "last_used_at"):
            if item.get(field):
                item[field] = item[field].isoformat()
        result.append(item)
    return result

async def revoke_api_key(user_id, key_id):
    await _ensure_table()
    result = await _db().execute("""
        update public.api_keys set revoked_at=now()
        where id=$1 and telegram_id=$2 and revoked_at is null
    """, int(key_id), int(user_id))
    try:
        return int(str(result).rsplit(" ", 1)[-1]) > 0
    except (TypeError, ValueError):
        return False

async def authenticate_api_key(token):
    if not isinstance(token, str) or not token.startswith(_PREFIX) or len(token) > 128:
        return None
    await _ensure_table()
    row = await _db().fetchrow("""
        update public.api_keys k set last_used_at=now()
        from public.users u
        where k.telegram_id=u.telegram_id and k.key_hash=$1
          and k.revoked_at is null and (k.expires_at is null or k.expires_at>now())
          and coalesce(u.admin_banned,false)=false
        returning k.telegram_id,k.scopes,u.telegram_first_name,u.telegram_last_name,u.telegram_username
    """, _hash(token))
    if not row:
        return None
    return {
        "id": int(row["telegram_id"]),
        "first_name": row["telegram_first_name"] or "",
        "last_name": row["telegram_last_name"] or "",
        "username": row["telegram_username"] or "",
        "_auth_scopes": list(row["scopes"] or []),
        "_auth_method": "api_key",
    }

def request_api_key(request):
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("X-API-Key", "").strip()

def require_scope(user, scope):
    scopes = set(user.get("_auth_scopes") or [])
    if scope not in scopes:
        raise web.HTTPForbidden(text="API key does not have the required scope.")
