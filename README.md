# Soatcha

Telegram userbot boshqaruv boti. Python 3.11+, aiogram 3, Telethon, SQLite.

## Ishga tushirish
1. `.env.example` faylini `.env` ga nusxalang.
2. `BOT_TOKEN`, `API_ID`, `API_HASH` va `ENCRYPTION_KEY` qiymatlarini kiriting.
3. `pip install -r requirements.txt`
4. `python bot.py`

Fernet kalitini yaratish: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

Login kodi va 2FA paroli saqlanmaydi. Session bazada Fernet bilan shifrlanadi. `/logout` ulanish va sozlamalarni o‘chiradi.
