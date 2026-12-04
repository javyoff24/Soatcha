# Soatcha
Telegram profilingizdagi ismga jonli soat qo‘shish va bio sanagichlarini boshqarish boti.

## Ishga tushirish
1. `.env.example` faylini `.env` ga nusxalang.
2. `BOT_TOKEN`, `API_ID`, `API_HASH`, `ADMIN_ID` qiymatlarini kiriting.
3. Fernet kaliti yarating: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
4. `pip install -r requirements.txt`
5. `python bot.py`

## Telegram akkauntini ulash
Botda /start → “Telegram akkauntini ulash” tugmasini bosing. Telefon raqami, Telegram tasdiqlash kodi va zarur bo‘lsa 2FA paroli so‘raladi. Kod/parol xabarlari o‘chirishga harakat qilinadi, logga yozilmaydi; session Fernet bilan shifrlanib SQLite’da saqlanadi. Faqat o‘zingiz ishonadigan bot/serverda foydalaning. Hech kimga kod yoki 2FA parolingizni bermang. /cancel ulanishni bekor qiladi.

## Standart sozlamalar
- Akkaunt ulangach profil soati avtomatik yoqiladi.
- Vaqt mintaqasi: Asia/Tashkent.
- Ajratgich: |, shrift: oddiy.
- Bio sanagichlari foydalanuvchi tanlagandan keyin yoqiladi.

## Bio shablonlari
- Ramazon — Hijriy taqvim asosida keyingi 1-Ramazon sanasini hisoblaydi (mahalliy hilol e’lonidan farq qilishi mumkin).
- Yangi yil — keyingi 1-yanvargacha.
- Tug‘ilgan kun — foydalanuvchi kiritgan oy/kun.
- Mustaqillik kuni — har yili 1-sentabr.
- O‘z shablonim — `{days}` va sana: `Matn {days} kun qoldi | 2027-05-10`.

## Buyruqlar
/start — bosh menyu; /settings — sozlamalar; /biolist — sanagichlar; /bioclear — sanagichlarni tozalash; /logout — akkauntni uzish.

## Render
Build: `pip install -r requirements.txt`; Start: `python bot.py`. Doimiy SQLite ma’lumotlari uchun Persistent Disk kerak. Bitta instance ishlating.
