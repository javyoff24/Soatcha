import aiosqlite
from cryptography.fernet import Fernet
from config import DB_PATH,ENCRYPTION_KEY
_cipher=Fernet(ENCRYPTION_KEY.encode())
async def init_db():
 async with aiosqlite.connect(DB_PATH) as db:
  await db.execute("""CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1),session BLOB,first_name TEXT DEFAULT '',last_name TEXT DEFAULT '',original_bio TEXT DEFAULT '',clock_enabled INTEGER DEFAULT 0,separator TEXT DEFAULT '|',font_name TEXT DEFAULT 'plain',timezone TEXT DEFAULT 'Asia/Tashkent',bio_enabled INTEGER DEFAULT 0,bio_templates TEXT DEFAULT '[]')""")
  await db.execute("INSERT OR IGNORE INTO settings(id) VALUES(1)")
  cur=await db.execute("PRAGMA table_info(settings)")
  cols={row[1] for row in await cur.fetchall()}
  if "original_bio" not in cols: await db.execute("ALTER TABLE settings ADD COLUMN original_bio TEXT DEFAULT ''")
  await db.commit()
async def get_settings():
 async with aiosqlite.connect(DB_PATH) as db:
  db.row_factory=aiosqlite.Row
  cur=await db.execute("SELECT * FROM settings WHERE id=1")
  row=await cur.fetchone()
  return dict(row)
async def set_value(key,value):
 allowed={"session","first_name","last_name","original_bio","clock_enabled","separator","font_name","timezone","bio_enabled","bio_templates"}
 if key not in allowed: raise ValueError("Invalid setting")
 async with aiosqlite.connect(DB_PATH) as db:
  await db.execute(f"UPDATE settings SET {key}=? WHERE id=1",(value,))
  await db.commit()
async def save_session(value): await set_value("session",_cipher.encrypt(value.encode()))
def decrypt_session(value): return _cipher.decrypt(bytes(value)).decode() if value else None
async def clear_session(): await set_value("session",None)
