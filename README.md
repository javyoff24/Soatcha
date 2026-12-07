# Soatcha
Telegram profilidagi ismga har daqiqada yangilanadigan soat qo‘shish va bio sanagichlarini boshqarish boti.

## Foydalanuvchilar
Bot hammaga ochiq: har bir Telegram foydalanuvchisi `/start` orqali kiradi, o‘z Telegram akkauntini ulaydi va faqat o‘z profil sozlamalarini boshqaradi. Telethon sessionlari foydalanuvchi ID bo‘yicha alohida saqlanadi va Fernet bilan shifrlanadi. Admin panel faqat `ADMIN_ID` egasiga ko‘rinadi.

## Litsenziya va maxfiylik

- [LICENSE](LICENSE) — original Soatcha kodi va hujjatlari uchun MIT litsenziyasi.
- [Maxfiylik siyosati](PRIVACY_POLICY.md) — o‘zbekcha va inglizcha.
- Wordle lug‘ati alohida GPL-2.0 litsenziyasida; manba va to‘liq matn `data/WORDLIST_SOURCE.md` hamda `data/WORDLIST_LICENSE.txt` fayllarida.

## Sozlash
1. `.env.example` faylini `.env` ga nusxalang.
2. `BOT_TOKEN`, `API_ID`, `API_HASH`, `ADMIN_ID`, `DATABASE_URL` va Render HTTPS manzilingiz bilan `MINIAPP_URL=https://YOUR-SERVICE.onrender.com/app` qiymatini kiriting.
3. Fernet kaliti yarating: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
4. `ENCRYPTION_KEY` ga yaratilgan kalitni kiriting.
5. `pip install -r requirements.txt`
6. `python bot.py`

## Supabase PostgreSQL
Supabase loyihasida **Connect → Session pooler** orqali connection string oling. Render Free IPv4 bilan ishlashi uchun Session Pooler manzilidan foydalaning (odatda port `5432`). Bot PostgreSQL ulanishida SSL talab qiladi. `DATABASE_URL` qiymatini Render Environment Variables ichiga maxfiy qiymat sifatida kiriting. Parolni GitHub repository yoki chatga joylamang.

## Telegram akkauntini ulash
Botda /start → “Telegram akkauntini ulash” tugmasini bosing. Faqat o‘zingizning telefon raqamingizni contact orqali ulashing. Login kodi faqat botdagi raqamli inline tugmalar orqali kiritiladi; kodni chatga yozmang. Zarur bo‘lsa 2FA parolini kiriting. Session alohida shifrlanib saqlanadi. Hech kimga kod yoki 2FA parolingizni bermang.

## Funksiyalar
- Soat har 60 soniyada, daqiqa chegarasiga mos ravishda yangilanadi.
- Soat o‘chirilganda profil ismi asl holiga qaytariladi.
- Vaqt mintaqasi, ajratgich va shrift tanlovida faol variant yonida ✅ belgisi turadi.
- Bio shablonlari: Ramazon, Yangi yil, tug‘ilgan kun, Mustaqillik kuni va maxsus sana.
- Har bir foydalanuvchining bio shablonlari va profil sozlamalari alohida; shablonlarni alohida o‘chirish mumkin.
- Admin: `/admin` statistik panel, `/adminusers` foydalanuvchilar ro‘yxati.

## Telegram Inline Mode
1. Telegram’da `@BotFather` ga kiring va `/setinline` yuboring.
2. `@SoatchaBot` ni tanlang va inline placeholder sifatida `Soatcha’dan qidirish...` yozing.
3. Istalgan chatda `@SoatchaBot` deb yozib, `soat`, `profil`, `wordle`, `tilak`, `salom`, `rahmat` yoki `band` so‘zlari bilan qidiring.
4. Soat natijasi foydalanuvchining Soatcha sozlamasidagi vaqt mintaqasini ishlatadi; Wordle natijasi esa aynan shu foydalanuvchining bugungi o‘yin progressidan tuziladi. Natijalar Telegram’da shaxsiy keshlanadi.

Inline rejim kod orqali tayyor, ammo Telegram xavfsizlik sababli uni BotFather’da bir marta yoqish talab etiladi. `/setinline` yoqilmaguncha Telegram `@BotUsername` qidiruvini botga yubormaydi.

## Telegram Mini App
Render servisining HTTPS manzilini `MINIAPP_URL` ga `/app` yo‘li bilan kiriting (masalan, `https://your-service.onrender.com/app`). Bot menyusida **Soatcha Mini App** tugmasi paydo bo‘ladi. Mini App faqat Telegram ichidan ochiladi va har bir API so‘rovida Telegram `initData` imzosi serverda tekshiriladi. Mini App orqali profil soati va Auto Reply sozlamalarini boshqarish mumkin.

## Render
Build: `pip install -r requirements.txt`; Start: `python bot.py`. Bitta instance ishlating: schedulerlar takrorlanmasligi kerak. Render Free fayl tizimi doimiy emas, shu sababli SQLite ishlatilmaydi — foydalanuvchi sessionlari Supabase PostgreSQL’da saqlanadi. Render va Supabase Free tariflarida uyqu/vaqtinchalik pauza bo‘lishi mumkin; muntazam uptime ping faqat web servisni uyg‘oq tutishga yordam beradi, Supabase Free loyihasining pauza siyosatini bekor qilmaydi.
