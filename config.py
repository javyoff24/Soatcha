import os
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "").strip()
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()\nMINIAPP_URL = os.getenv("MINIAPP_URL", "").strip()

if not all([BOT_TOKEN, API_ID, API_HASH, ENCRYPTION_KEY, ADMIN_ID]):
    raise RuntimeError("BOT_TOKEN, API_ID, API_HASH, ENCRYPTION_KEY va ADMIN_ID .env da kiritilishi shart")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL Supabase PostgreSQL ulanish manzili kiritilishi shart")
