# Soatcha — Maxfiylik siyosati

**Kuchga kirgan sana:** 2026-yil 7-dekabr

Soatcha — Telegram bot, Telegram Mini App va unga tegishli API/MCP xizmatlari. Ushbu siyosat xizmatdan foydalanganda qanday ma’lumotlar qayta ishlanishini, nima maqsadda ishlatilishini va qanday boshqarishingiz mumkinligini tushuntiradi.

## 1. Qanday ma’lumotlar qayta ishlanadi

Xizmat funksiyalariga qarab quyidagi ma’lumotlar saqlanishi yoki qayta ishlanishi mumkin:

- **Telegram identifikatorlari va profil ma’lumotlari:** Telegram user ID, ism, familiya, username va akkaunt ulash jarayonida ixtiyoriy ravishda yuborilgan telefon raqami.
- **Telegram ulanish ma’lumotlari:** Telegram akkauntingizni ulash uchun yaratiladigan sessiya. Saqlanadigan sessiya ma’lumoti Fernet yordamida shifrlanadi.
- **Profil sozlamalari:** ism/familiya uchun soat sozlamalari, vaqt mintaqasi, shrift, bio matni va shablonlari.
- **Auto Reply sozlamalari:** javob matnlari, kalit so‘z qoidalari, jadval, istisnolar va javob yuborish cheklovlari.
- **Wordle ma’lumotlari:** kunlik jumboq sanasi, taxminlar va o‘yin holati.
- **API/MCP ma’lumotlari:** API kalitining xeshi va qisqa prefiksi, nomi, ruxsat doirasi, yaratilgan/amal qilish/bekor qilingan sanalari hamda oxirgi ishlatilgan vaqti. To‘liq API kaliti xesh ko‘rinishida saqlanmaydi; u yaratilganda faqat bir marta ko‘rsatiladi.
- **Texnik va xavfsizlik ma’lumotlari:** xizmat ishlashi, xatolarni aniqlash, suiiste’molning oldini olish va administrator harakatlarini audit qilish uchun zarur bo‘lgan loglar.

## 2. Telegram xabarlariga kirish

Auto Reply yoqilgan va Telegram akkauntingiz ulangan bo‘lsa, Soatcha Telegram orqali kelgan shaxsiy xabarlarni avtomatik javob qoidalariga mosligini tekshirish uchun qayta ishlaydi. Xabar matni javobni tanlash jarayonida ishlatiladi; amaldagi kod xabar matnlarini doimiy ma’lumotlar bazasiga yozmaydi. Yuborilgan javoblar bo‘yicha jo‘natuvchi identifikatori, oxirgi yuborish vaqti va hisoblagich cooldown mexanizmi uchun saqlanadi.

Soatcha sizning Telegram akkauntingizdagi amallarni faqat xizmatning tanlangan funksiyalarini bajarish uchun ishlatadi. Telegram akkauntingiz xavfsizligi uchun Telegram tasdiqlash kodi yoki 2FA parolini hech kimga bermang.

## 3. Ma’lumotlardan foydalanish maqsadlari

Ma’lumotlar quyidagi maqsadlarda ishlatiladi:

- Telegram akkauntingizni ulash va xizmatni sizga ko‘rsatish;
- soat, bio va Auto Reply funksiyalarini bajarish;
- Wordle natijalari va kundalik o‘yin jarayonini saqlash;
- siz yaratgan API kalitlari orqali ruxsat etilgan API/MCP so‘rovlarini tasdiqlash;
- xavfsizlik, nosozliklarni aniqlash, suiiste’mol va spamning oldini olish;
- qonuniy majburiyatlarni bajarish.

Ma’lumotlaringiz reklama maqsadida sotilmaydi.

## 4. Uchinchi tomon xizmatlari

Soatcha ishlashi uchun quyidagi xizmatlardan foydalanadi:

- **Telegram:** bot, Mini App, akkaunt ulash va Telegram API orqali xabar/profil funksiyalari.
- **Supabase / PostgreSQL:** foydalanuvchi sozlamalari, shifrlangan sessiyalar, o‘yin jarayoni va xizmat metama’lumotlarini saqlash.
- **Render:** bot va veb/API xizmatlarini joylashtirish.

Ushbu provayderlar o‘z maxfiylik siyosati va infratuzilmasi shartlariga muvofiq texnik ma’lumotlarni qayta ishlashi mumkin. Soatcha ushbu provayderlarning mustaqil amaliyotlarini nazorat qilmaydi.

## 5. Saqlash va xavfsizlik

Ma’lumotlar xizmatni taqdim etish uchun zarur bo‘lgan muddat davomida saqlanadi. Saqlash muddati ma’lumot turiga va texnik/zaxira nusxalar siyosatiga bog‘liq. Sessiya ma’lumotlari ma’lumotlar bazasiga yozilishidan oldin shifrlanadi; API kalitlari esa xeshlangan holda saqlanadi. Tarmoq va ma’lumotlar bazasi xavfsizligi uchun mavjud provayder imkoniyatlaridan foydalaniladi.

Internet orqali uzatish yoki elektron saqlashning hech bir usuli mutlaq xavfsizlikni kafolatlamaydi.

## 6. Sizning tanlovlaringiz va ma’lumotlarni o‘chirish

- Botdagi ulanishni uzish funksiyasi Telegram sessiyasini bekor qiladi va avtomatlashtirishni to‘xtatadi.
- API kalitlarini /apikeys orqali ko‘rishingiz va bekor qilishingiz mumkin.
- Mini App va bot sozlamalarida soat, bio va Auto Reply funksiyalarini o‘chirishingiz mumkin.
- Saqlangan hisob ma’lumotlari va boshqa shaxsiy ma’lumotlarni o‘chirish bo‘yicha so‘rov yuborish uchun bot orqali xizmat administratoriga murojaat qiling: [@soatchauzbot](https://t.me/soatchauzbot). So‘rovni tekshirish uchun Telegram akkauntingizni tasdiqlash talab qilinishi mumkin.

Ayrim texnik loglar, xavfsizlik yozuvlari yoki zaxira nusxalari qonuniy, xavfsizlik yoki texnik sabablar bilan cheklangan muddat saqlanishi mumkin.

## 7. Bolalar

Soatcha bolalar uchun maxsus mo‘ljallanmagan. Agar voyaga yetmagan shaxs ma’lumotlari tegishli roziliksiz yuborilgan deb hisoblasangiz, administratorga murojaat qiling.

## 8. Siyosatdagi o‘zgarishlar

Xizmat funksiyalari yoki qonunchilik o‘zgarsa, ushbu siyosat yangilanishi mumkin. Yangilangan nusxa ushbu GitHub repository’da e’lon qilinadi; yuqoridagi sana oxirgi kuchga kirish sanasini bildiradi.

## 9. Aloqa

Maxfiylik, ma’lumotlarga kirish yoki ularni o‘chirish bo‘yicha savollar uchun [Soatcha Telegram botiga](https://t.me/soatchauzbot) yozing.

---

# Soatcha — Privacy Policy

**Effective date:** 7 December 2026

Soatcha provides a Telegram bot, Telegram Mini App, and related API/MCP services. This policy explains what information may be processed when you use the service and how you can manage it.

## 1. Information we process

Depending on the features you use, Soatcha may process:

- **Telegram identifiers and profile details:** Telegram user ID, first and last name, username, and phone number if you choose to share it during account linking.
- **Telegram connection data:** the Telegram session used to connect your account. Stored session data is encrypted using Fernet.
- **Profile settings:** clock/name formatting, timezone, font, bio text, and templates.
- **Auto Reply settings:** reply text, keyword rules, schedules, exceptions, and cooldown settings.
- **Wordle data:** puzzle date, guesses, and game status.
- **API/MCP metadata:** API-key hash and short prefix, name, scopes, creation/expiry/revocation timestamps, and last-used timestamp. Full API keys are shown only once when created; they are not stored in plaintext.
- **Technical and security logs:** information needed to operate the service, diagnose errors, prevent abuse, and audit administrator actions.

## 2. Telegram messages

When Auto Reply is enabled and your Telegram account is connected, Soatcha processes incoming private-message text through Telegram to determine whether an automatic reply rule matches. The current implementation uses message text for matching and does not persist message contents in its database. For cooldown handling, it stores the sender's Telegram identifier, last reply time, and a counter.

Soatcha uses your connected Telegram account to perform the features you enable. Never share your Telegram login code or two-step-verification password with anyone.

## 3. Why information is used

Information is used to connect your Telegram account, provide clock/bio/Auto Reply features, maintain Wordle progress, authenticate authorized API/MCP requests, protect the service, diagnose technical issues, prevent abuse, and comply with legal obligations.

Your information is not sold for advertising.

## 4. Third-party providers

Soatcha relies on:

- **Telegram** for bot, Mini App, account connection, and Telegram API functionality.
- **Supabase / PostgreSQL** to store settings, encrypted sessions, game progress, and service metadata.
- **Render** to host the bot and web/API services.

These providers may process technical information under their own terms and privacy policies. Soatcha does not control their independent practices.

## 5. Retention and security

Information is retained for as long as needed to provide the service. Retention depends on the type of information and technical or backup policies. Session data is encrypted before database storage, and API keys are stored as hashes. Available provider security features are used to protect infrastructure and data.

No method of transmission or electronic storage can be guaranteed to be completely secure.

## 6. Your choices and deletion requests

You can disconnect your Telegram account to revoke the stored session and stop automation, disable individual features in the bot or Mini App, and view or revoke API keys with /apikeys.

To request deletion of stored account information, contact the service administrator through [@soatchauzbot](https://t.me/soatchauzbot). We may need to verify that you control the relevant Telegram account.

Some technical logs, security records, or backups may remain for a limited period where required for legal, security, or operational reasons.

## 7. Children

Soatcha is not specifically designed for children. If you believe a minor's information was provided without appropriate consent, contact the administrator.

## 8. Changes

This policy may be updated as the service or applicable requirements change. The current version will be published in this GitHub repository. The effective date above identifies the date of the latest version.

## 9. Contact

For privacy questions, access requests, or deletion requests, contact the [Soatcha Telegram bot](https://t.me/soatchauzbot).
