import os
from dotenv import load_dotenv
load_dotenv()
BOT_TOKEN=os.getenv("BOT_TOKEN","").strip()
API_ID=int(os.getenv("API_ID","0"))
API_HASH=os.getenv("API_HASH","").strip()
ENCRYPTION_KEY=os.getenv("ENCRYPTION_KEY","").strip()
ADMIN_ID=int(os.getenv("ADMIN_ID","0"))
DB_PATH=os.getenv("DB_PATH","soatcha.db")
if not BOT_TOKEN or not API_ID or not API_HASH or not ENCRYPTION_KEY or not ADMIN_ID:
    raise RuntimeError("BOT_TOKEN, API_ID, API_HASH, ENCRYPTION_KEY va ADMIN_ID .env da kiritilishi shart")
