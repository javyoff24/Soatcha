# Soatcha
Telegram profilidagi ismga har daqiqada yangilanadigan soat qo‘shish va bio sanagichlarini boshqarish boti.

## Foydalanuvchilar
Bot hammaga ochiq: har bir Telegram foydalanuvchisi `/start` orqali kiradi, o‘z Telegram akkauntini ulaydi va faqat o‘z profil sozlamalarini boshqaradi. Telethon sessionlari foydalanuvchi ID bo‘yicha alohida saqlanadi va Fernet bilan shifrlanadi. Admin panel faqat `ADMIN_ID` egasiga ko‘rinadi.

## Ishga tushirish
1. `.env.example` faylini `.env` ga nusxalang.
2. `BOT_TOKEN`, `API_ID`, `API_HASH`, `ADMIN_ID` qiymatlarini kiriting.
3. Fernet kaliti yarating: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
4. `pip install -r requirements.txt`
5. `python bot.py`

## Telegram akkauntini ulash
Botda /start → “Telegram akkauntini ulash” tugmasini bosing. Faqat o‘zingizning telefon raqamingizni contact orqali ulashing. Login kodi faqat botdagi raqamli inline tugmalar orqali kiritiladi; kodni chatga yozmang. Zarur bo‘lsa 2FA parolini kiriting. Session alohida shifrlanib saqlanadi. Hech kimga kod yoki 2FA parolingizni bermang.

## Funksiyalar
- Soat har 60 soniyada, daqiqa chegarasiga mos ravishda yangilanadi.
- Yangilash muvaffaqiyati va xatolari server logida qayd etiladi.
- Vaqt mintaqasi, ajratgich va shrift tanlovida faol variant yonida ✅ belgisi turadi.
- Har bir foydalanuvchining bio shablonlari va profil sozlamalari alohida.
- Admin: `/admin` statistik panel, `/adminusers` foydalanuvchilar ro‘yxati.

## Render
Build: `pip install -r requirements.txt`; Start: `python bot.py`. SQLite uchun Persistent Disk ulash tavsiya etiladi. Bir nechta instance ishga tushirmang: schedulerlar takrorlanishi mumkin. Public foydalanishda doimiy disk va zaxira nusxa zarur.
