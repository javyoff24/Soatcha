# Soatcha
Telegram profilingizdagi ismga soat qo‘shish va bio sanagichlarini boshqarish boti.

## Xavfsiz ulanish
Telegram login kodi va 2FA paroli bot chatida so‘ralmaydi. Userbot hisobini faqat o‘zingiz boshqaradigan kompyuter/server terminalida `python authorize.py` buyrug‘i bilan ulang. Session Fernet bilan shifrlanib SQLite bazasida saqlanadi. Bot faqat `ADMIN_ID` egasiga xizmat qiladi.

## O‘rnatish (Python 3.11+)
1. `.env.example` ni `.env` ga nusxalang.
2. @BotFather tokeni, https://my.telegram.org API_ID/API_HASH, Telegram raqamli user ID va Fernet kalitini kiriting.
3. Kalit yarating: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
4. `pip install -r requirements.txt`
5. Hisobni terminalda ulang: `python authorize.py` (kod/2FA faqat terminalda).
6. `python bot.py`

## Funksiyalar
- Ismda jonli soat
- Ajratgich: | • — ⏰
- Raqam shriftlari: oddiy, qalin, doirali, sans, yuqori indeks
- Vaqt mintaqasi
- Bir nechta bio sanagich shabloni: `🎂 Tug‘ilgan kunimgacha {days} kun qoldi | 2027-05-10`
- `/logout` — session va sozlamalarni o‘chirish

## Render
Build: `pip install -r requirements.txt`; Start: `python bot.py`. Persistent Disk ulang va `DB_PATH=/var/data/soatcha.db` belgilang. Environment variables: `BOT_TOKEN`, `API_ID`, `API_HASH`, `ENCRYPTION_KEY`, `ADMIN_ID`. Bitta instance ishlating.
