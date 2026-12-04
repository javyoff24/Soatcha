import aiosqlite
from cryptography.fernet import Fernet
from config import DB_PATH, ENCRYPTION_KEY
cipher=Fernet(ENCRYPTION_KEY.encode())
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY, session BLOB, first_name TEXT DEFAULT '', last_name TEXT DEFAULT '', clock_enabled INTEGER DEFAULT 0, separator TEXT DEFAULT '|', font_name TEXT DEFAULT 'plain', timezone TEXT DEFAULT 'Asia/Tashkent', bio_enabled INTEGER DEFAULT 0, bio_templates TEXT DEFAULT '[]')''')
        await db.commit()
async def ensure_user(uid):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('INSERT OR IGNORE INTO users(user_id) VALUES(?)',(uid,)); await db.commit()
async def get_user(uid):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory=aiosqlite.Row
        cur=await db.execute('SELECT * FROM users WHERE user_id=?',(uid,)); row=await cur.fetchone()
        return dict(row) if row else None
async def set_value(uid,key,value):
    allowed={'session','first_name','last_name','clock_enabled','separator','font_name','timezone','bio_enabled','bio_templates'}
    if key not in allowed: raise ValueError('Invalid field')
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f'UPDATE users SET {key}=? WHERE user_id=?',(value,uid)); await db.commit()
async def save_session(uid,value): await set_value(uid,'session',cipher.encrypt(value.encode()))
def decrypt_session(value): return cipher.decrypt(bytes(value)).decode() if value else None
async def delete_user(uid):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM users WHERE user_id=?',(uid,)); await db.commit()
