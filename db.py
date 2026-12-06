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
    "bio_text": "",
    "clock_enabled": False,
    "separator": "|",
    "font_name": "plain",
    "timezone": "Asia/Tashkent",
    "bio_enabled": False,
    "bio_templates": "[]",
    "bio_font": "plain",
    "auto_reply_enabled": False,
    "auto_reply_mode": "both",
    "auto_reply_away": False,
    "auto_reply_message": "Salom! 👋 Hozir bandman. Imkon topishim bilan sizga javob yozaman.",
    "auto_reply_start": "22:00",
    "auto_reply_end": "08:00",
    "auto_reply_cooldown_hours": 6,
    "auto_reply_ignore_contacts": False,
    "auto_reply_exceptions": "[]",
    "auto_reply_rules": "[]",
    "admin_banned": False,
}
ALLOWED = set(DEFAULTS)


async def init_db():
    global _pool
    if _pool is not None:
        return
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL Supabase PostgreSQL ulanish manzili sozlanmagan")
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
                bio_text text not null default '',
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
        await conn.execute("""
            alter table public.users
            add column if not exists bio_text text not null default '',
            add column if not exists auto_reply_enabled boolean not null default false,
            add column if not exists auto_reply_mode text not null default 'both',
            add column if not exists auto_reply_away boolean not null default false,
            add column if not exists auto_reply_message text not null default 'Salom! Hozir bandman. Imkon topishim bilan javob yozaman.',
            add column if not exists auto_reply_start text not null default '22:00',
            add column if not exists auto_reply_end text not null default '08:00',
            add column if not exists auto_reply_cooldown_hours integer not null default 6,
            add column if not exists auto_reply_ignore_contacts boolean not null default false,
            add column if not exists auto_reply_exceptions jsonb not null default '[]'::jsonb,
            add column if not exists bio_font text not null default 'plain',
            add column if not exists auto_reply_rules jsonb not null default '[]'::jsonb,
            add column if not exists admin_banned boolean not null default false,
            add column if not exists telegram_first_name text not null default '',
            add column if not exists telegram_last_name text not null default '',
            add column if not exists telegram_username text not null default '',
            add column if not exists telegram_phone text not null default ''
        """)
        await conn.execute("""
            create table if not exists public.wordle_progress (
                telegram_id bigint not null references public.users(telegram_id) on delete cascade,
                puzzle_date date not null,
                guesses jsonb not null default '[]'::jsonb,
                status text not null default 'playing' check (status in ('playing','won','lost')),
                updated_at timestamptz not null default now(),
                primary key (telegram_id, puzzle_date)
            )
        """)
        await conn.execute("alter table public.wordle_progress enable row level security")
        await conn.execute("""
            create table if not exists public.auto_reply_logs (
                owner_id bigint not null,
                sender_id bigint not null,
                last_sent_at timestamptz not null default now(),
                reply_count integer not null default 1,
                reserved_at timestamptz,
                primary key (owner_id, sender_id)
            )
        """)
        await conn.execute("alter table public.auto_reply_logs add column if not exists reserved_at timestamptz")
        await conn.execute("alter table public.auto_reply_logs enable row level security")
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
        "select telegram_id as user_id, session, first_name, last_name, original_bio, bio_text, "
         "clock_enabled, separator, font_name, timezone, bio_enabled, bio_templates, bio_font, "
        "auto_reply_enabled, auto_reply_mode, auto_reply_away, auto_reply_message, auto_reply_start, auto_reply_end, "
        "auto_reply_cooldown_hours, auto_reply_ignore_contacts, auto_reply_exceptions, auto_reply_rules, "
        "created_at, updated_at from public.users where telegram_id=$1",
        int(user_id),
    )
    data = dict(row)
    templates = data.get("bio_templates") or []
    while isinstance(templates, str):
        try:
            templates = json.loads(templates)
        except (TypeError, ValueError):
            templates = []
            break
    data["bio_templates"] = json.dumps(templates if isinstance(templates, list) else [], ensure_ascii=False)
    for key in ("auto_reply_exceptions", "auto_reply_rules"):
        value = data.get(key) or []
        while isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                value = []
                break
        data[key] = json.dumps(value if isinstance(value, list) else [], ensure_ascii=False)
    return data


async def set_value(key, value, user_id):
    if key not in ALLOWED:
        raise ValueError("Invalid setting")
    await ensure_user(user_id)
    if key == "session" and isinstance(value, (bytes, bytearray)):
        value = bytes(value).decode("ascii")
    if key in ("clock_enabled", "bio_enabled", "auto_reply_enabled", "auto_reply_away", "auto_reply_ignore_contacts"):
        value = bool(value)
    if key in ("bio_templates", "auto_reply_exceptions", "auto_reply_rules"):
        value = json.loads(value) if isinstance(value, str) else value
        value = json.dumps(value, ensure_ascii=False)
        await _db().execute(
            f"update public.users set {key}=$1::jsonb, updated_at=now() where telegram_id=$2",
            value, int(user_id),
        )
    else:
        await _db().execute(
            f"update public.users set {key}=$1, updated_at=now() where telegram_id=$2",
            value, int(user_id),
        )


async def list_users():
    rows = await _db().fetch("""
        select telegram_id as user_id, telegram_first_name, telegram_last_name,
               telegram_username, telegram_phone, clock_enabled, bio_enabled,
               created_at, updated_at, (session is not null) as connected, admin_banned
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


async def get_auto_reply_log(owner_id, sender_id):
    return await _db().fetchrow(
        "select last_sent_at, reply_count from public.auto_reply_logs where owner_id=$1 and sender_id=$2",
        int(owner_id), int(sender_id),
    )


async def claim_auto_reply_slot(owner_id, sender_id, cooldown_hours):
    """Atomically reserve a sender slot without consuming cooldown on failure.

    Reservations expire after one minute if a process dies mid-send. The
    successful-send timestamp is only changed by record_auto_reply().
    """
    row = await _db().fetchrow("""
        insert into public.auto_reply_logs
            (owner_id, sender_id, last_sent_at, reply_count, reserved_at)
        values ($1, $2, 'epoch'::timestamptz, 0, now())
        on conflict (owner_id, sender_id) do update
        set reserved_at = now()
        where (public.auto_reply_logs.reserved_at is null
               or public.auto_reply_logs.reserved_at <= now() - interval '1 minute')
          and (public.auto_reply_logs.reply_count = 0
               or $3 = 0
               or public.auto_reply_logs.last_sent_at <= now() - make_interval(hours => $3))
        returning sender_id
    """, int(owner_id), int(sender_id), int(cooldown_hours))
    return row is not None


async def record_auto_reply(owner_id, sender_id):
    """Commit the cooldown only after Telegram confirms the message was sent."""
    await _db().execute("""
        insert into public.auto_reply_logs
            (owner_id, sender_id, last_sent_at, reply_count, reserved_at)
        values ($1, $2, now(), 1, null)
        on conflict (owner_id, sender_id) do update
        set last_sent_at = now(),
            reply_count = public.auto_reply_logs.reply_count + 1,
            reserved_at = null
    """, int(owner_id), int(sender_id))


async def release_auto_reply_slot(owner_id, sender_id):
    """Release a failed send reservation and preserve previous successful cooldown."""
    await _db().execute("""
        delete from public.auto_reply_logs
        where owner_id=$1 and sender_id=$2 and reply_count=0
    """, int(owner_id), int(sender_id))
    await _db().execute("""
        update public.auto_reply_logs
        set reserved_at=null
        where owner_id=$1 and sender_id=$2 and reply_count>0
    """, int(owner_id), int(sender_id))


async def auto_reply_stats(owner_id):
    row = await _db().fetchrow(
        "select coalesce(sum(reply_count),0) as total, count(*) filter (where reply_count > 0) as people "
        "from public.auto_reply_logs where owner_id=$1",
        int(owner_id),
    )
    return dict(row)


async def is_user_banned(user_id):
    await ensure_user(user_id)
    return bool(await _db().fetchval(
        "select admin_banned from public.users where telegram_id=$1", int(user_id)
    ))


async def set_user_banned(user_id, banned):
    await ensure_user(user_id)
    await _db().execute(
        "update public.users set admin_banned=$1, updated_at=now() where telegram_id=$2",
        bool(banned), int(user_id),
    )


async def log_admin_action(admin_id, action, target_id=None, details=""):
    await _db().execute("""
        create table if not exists public.admin_logs (
            id bigserial primary key,
            admin_id bigint not null,
            action text not null,
            target_id bigint,
            details text not null default '',
            created_at timestamptz not null default now()
        )
    """)
    await _db().execute(
        "insert into public.admin_logs(admin_id,action,target_id,details) values($1,$2,$3,$4)",
        int(admin_id), str(action)[:80], int(target_id) if target_id is not None else None, str(details)[:500],
    )


async def list_admin_logs(limit=20):
    await _db().execute("create table if not exists public.admin_logs (id bigserial primary key, admin_id bigint not null, action text not null, target_id bigint, details text not null default '', created_at timestamptz not null default now())")
    rows = await _db().fetch(
        "select admin_id, action, target_id, details, created_at from public.admin_logs order by id desc limit $1",
        max(1, min(int(limit), 100)),
    )
    return [dict(row) for row in rows]


async def update_telegram_profile(user_id, first_name="", last_name="", username="", phone=""):
    await ensure_user(user_id)
    await _db().execute(
        """update public.users set telegram_first_name=$1, telegram_last_name=$2,
           telegram_username=$3, telegram_phone=case when $4 <> '' then $4 else telegram_phone end,
           updated_at=now() where telegram_id=$5""",
        str(first_name or "")[:64], str(last_name or "")[:64],
        str(username or "").lstrip("@")[:64], str(phone or "")[:32], int(user_id),
    )


async def get_wordle_progress(user_id, puzzle_date):
    await ensure_user(user_id)
    await _db().execute(
        "insert into public.wordle_progress (telegram_id, puzzle_date) values ($1, $2) on conflict do nothing",
        int(user_id), puzzle_date,
    )
    row = await _db().fetchrow(
        "select guesses, status from public.wordle_progress where telegram_id=$1 and puzzle_date=$2",
        int(user_id), puzzle_date,
    )
    data = dict(row)
    guesses = data.get("guesses") or []
    if isinstance(guesses, str):
        guesses = json.loads(guesses)
    data["guesses"] = guesses if isinstance(guesses, list) else []
    return data


async def submit_wordle_guess(user_id, puzzle_date, guess, answer):
    """Atomically validate and save one guess, preventing double-submit races."""
    await ensure_user(user_id)
    async with _db().acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "select pg_advisory_xact_lock($1, $2)",
                int(user_id) % 2147483647,
                int(puzzle_date.strftime("%Y%m%d")),
            )
            await conn.execute(
                """insert into public.wordle_progress (telegram_id, puzzle_date)
                   values ($1, $2) on conflict do nothing""",
                int(user_id), puzzle_date,
            )
            row = await conn.fetchrow(
                """select guesses, status from public.wordle_progress
                   where telegram_id=$1 and puzzle_date=$2 for update""",
                int(user_id), puzzle_date,
            )
            guesses = row["guesses"] or []
            if isinstance(guesses, str):
                guesses = json.loads(guesses)
            if row["status"] != "playing":
                return {"guesses": guesses, "status": row["status"], "accepted": False}
            if len(guesses) >= 6:
                return {"guesses": guesses, "status": "lost", "accepted": False}
            guesses = [*guesses, {"word": guess}]
            status = "won" if guess == answer else ("lost" if len(guesses) >= 6 else "playing")
            await conn.execute(
                """update public.wordle_progress
                   set guesses=$1::jsonb, status=$2, updated_at=now()
                   where telegram_id=$3 and puzzle_date=$4""",
                json.dumps(guesses, ensure_ascii=True), status, int(user_id), puzzle_date,
            )
            return {"guesses": guesses, "status": status, "accepted": True}


# Hold a transaction-scoped advisory lock on a pinned connection. Keeping
# the transaction open also makes this safe with Supabase/PgBouncer transaction
# pooler URLs, where session-level locks cannot be relied on between queries.
BOT_POLL_LOCK_KEY = 73519482631057


async def acquire_bot_poll_lock():
    conn = await _db().acquire()
    transaction = conn.transaction()
    started = False
    try:
        await transaction.start()
        started = True
        await conn.execute("select pg_advisory_xact_lock($1)", BOT_POLL_LOCK_KEY)
        return conn, transaction
    except Exception:
        if started:
            await transaction.rollback()
        await _db().release(conn)
        raise


async def release_bot_poll_lock(lock):
    conn, transaction = lock
    try:
        # asyncpg.Transaction has no public is_active property. Roll back
        # directly; an already-finished transaction raises InterfaceError.
        try:
            await transaction.rollback()
        except asyncpg.InterfaceError:
            pass
    finally:
        await _db().release(conn)
