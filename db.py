import json
import asyncpg
from cryptography.fernet import Fernet
from config import DATABASE_URL, ENCRYPTION_KEY

_cipher = Fernet(ENCRYPTION_KEY.encode())
_pool = None
DEFAULTS = {
    "session": None,
    "first_name": "",
    "last_name": "",
    "original_bio": "",
    "clock_enabled": False,
    "separator": "|",
    "font_name": "plain",
    "timezone": "Asia/Tashkent",
    "bio_enabled": False,
    "bio_templates": "[]",
}
ALLOWED = set(DEFAULTS)

async def init_db():
    global _pool
    if _pool is not None:
        return
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL Supabase PostgreSQL ulanish manzili sozlanmagan")
    # Render Free is IPv4-only. Use Supabase's IPv4-compatible Supavisor
    # session-mode connection string (port 5432).
    _pool = await asyncpg.create_pool(
        DATABASE_URL,
        min_size=1,
        max_size=3,
        command_timeout=20,
        statement_cache_size=0,
        ssl="require",
        server_settings={"application_name": "soatcha-bot"},
    )
    async with _pool.acquire() as conn:
        await conn.execute("""
            create table if not exists public.users (
                telegram_id bigint primary key,
                session text,
                first_name text not null default '',
                last_name text not null default '',
                original_bio text not null default '',
                clock_enabled boolean not null default false,
                separator text not null default '|',
                font_name text not null default 'plain',
                timezone text not null default 'Asia/Tashkent',
                bio_enabled boolean not null default false,
                bio_templates jsonb not null default '[]'::jsonb,
                created_at timestamptz not null default now(),
                updated_at timestamptz not null default now()
            )
        """)
        await conn.execute("alter table public.users enable row level security")
        await conn.execute("""
            create index if not exists users_clock_enabled_idx
            on public.users (clock_enabled) where clock_enabled = true
        """)
        await conn.execute("""
            create index if not exists users_bio_enabled_idx
            on public.users (bio_enabled) where bio_enabled = true
        """)

async def close_db():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None

def _db():
    if _pool is None:
        raise RuntimeError("Database pool hali ishga tushmagan")
    return _pool

async def ensure_user(user_id):
    await _db().execute(
        "insert into public.users (telegram_id) values ($1) on conflict (telegram_id) do nothing",
        int(user_id),
    )

async def get_settings(user_id):
    await ensure_user(user_id)
    row = await _db().fetchrow(
        "select telegram_id as user_id, session, first_name, last_name, original_bio, "
        "clock_enabled, separator, font_name, timezone, bio_enabled, bio_templates, "
        "created_at, updated_at from public.users where telegram_id=$1",
        int(user_id),
    )
    data = dict(row)
    # asyncpg may return JSONB as a JSON string when using its default codec.
    # Decode it exactly once (and tolerate older double-encoded rows), then
    # preserve the handlers' expected JSON-string interface.
    templates = data.get("bio_templates") or []
    while isinstance(templates, str):
        try:
            templates = json.loads(templates)
        except (TypeError, ValueError):
            templates = []
            break
    if not isinstance(templates, list):
        templates = []
    data["bio_templates"] = json.dumps(templates, ensure_ascii=False)
    return data

async def set_value(key, value, user_id):
    if key not in ALLOWED:
        raise ValueError("Invalid setting")
    await ensure_user(user_id)
    if key == "session" and isinstance(value, (bytes, bytearray)):
        value = bytes(value).decode("ascii")
    if key in ("clock_enabled", "bio_enabled"):
        value = bool(value)
    if key == "bio_templates":
        value = json.loads(value) if isinstance(value, str) else value
        value = json.dumps(value, ensure_ascii=False)
    if key == "bio_templates":
        await _db().execute(
            "update public.users set bio_templates=$1::jsonb, updated_at=now() where telegram_id=$2",
            value, int(user_id),
        )
    else:
        await _db().execute(
            f"update public.users set {key}=$1, updated_at=now() where telegram_id=$2",
            value, int(user_id),
        )

async def list_users():
    rows = await _db().fetch("""
        select telegram_id as user_id, clock_enabled, bio_enabled,
               created_at, updated_at, (session is not null) as connected
        from public.users order by created_at desc
    """)
    return [dict(row) for row in rows]

async def save_session(value, user_id):
    encrypted = _cipher.encrypt(value.encode())
    await set_value("session", encrypted, user_id)

def decrypt_session(value):
    if not value:
        return None
    raw = value.encode("ascii") if isinstance(value, str) else bytes(value)
    return _cipher.decrypt(raw).decode()

async def clear_session(user_id):
    await set_value("session", None, user_id)
