import aiosqlite
from cryptography.fernet import Fernet
from config import DB_PATH, ENCRYPTION_KEY, ADMIN_ID

_cipher = Fernet(ENCRYPTION_KEY.encode())
DEFAULTS = {
    "session": None, "first_name": "", "last_name": "", "original_bio": "",
    "clock_enabled": 0, "separator": "|", "font_name": "plain",
    "timezone": "Asia/Tashkent", "bio_enabled": 0, "bio_templates": "[]",
}

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, session BLOB, first_name TEXT DEFAULT '',
            last_name TEXT DEFAULT '', original_bio TEXT DEFAULT '',
            clock_enabled INTEGER DEFAULT 0, separator TEXT DEFAULT '|',
            font_name TEXT DEFAULT 'plain', timezone TEXT DEFAULT 'Asia/Tashkent',
            bio_enabled INTEGER DEFAULT 0, bio_templates TEXT DEFAULT '[]',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        # One-time, non-destructive migration: keep the existing owner's encrypted session.
        cur = await db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='settings'")
        if await cur.fetchone():
            cur = await db.execute("SELECT * FROM settings WHERE id=1")
            old = await cur.fetchone()
            if old:
                cols = [x[1] for x in await (await db.execute("PRAGMA table_info(settings)")).fetchall()]
                data = dict(zip(cols, old))
                keys = list(DEFAULTS)
                vals = [data.get(k, DEFAULTS[k]) for k in keys]
                await db.execute(
                    "INSERT OR IGNORE INTO users(user_id," + ",".join(keys) + ") VALUES(" +
                    ",".join("?" for _ in range(len(keys)+1)) + ")",
                    [ADMIN_ID] + vals
                )
        await db.commit()

async def ensure_user(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (int(user_id),))
        await db.commit()

async def get_settings(user_id=ADMIN_ID):
    await ensure_user(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (int(user_id),))
        return dict(await cur.fetchone())

async def set_value(key, value, user_id=ADMIN_ID):
    if key not in DEFAULTS:
        raise ValueError("Invalid setting")
    await ensure_user(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {key}=?, updated_at=CURRENT_TIMESTAMP WHERE user_id=?", (value, int(user_id)))
        await db.commit()

async def list_users():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT user_id, clock_enabled, bio_enabled, created_at, updated_at, CASE WHEN session IS NULL THEN 0 ELSE 1 END AS connected FROM users ORDER BY created_at DESC")
        return [dict(x) for x in await cur.fetchall()]

async def save_session(value, user_id=ADMIN_ID):
    await set_value("session", _cipher.encrypt(value.encode()), user_id)

def decrypt_session(value):
    return _cipher.decrypt(bytes(value)).decode() if value else None

async def clear_session(user_id=ADMIN_ID):
    await set_value("session", None, user_id)
