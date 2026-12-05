import json
from datetime import date, datetime
from zoneinfo import ZoneInfo
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from db import get_settings, set_value
from keyboards import settings_menu, choices, bio_templates
from fonts import FONTS
from bio_fonts import BIO_FONTS, apply_bio_font
from services.userbot import userbot
from services.bio import refresh_bio

router=Router()
class Bio(StatesGroup):
    template=State()
    birthday=State()

async def show(c):
    await c.message.edit_text("⚙️ <b>Sozlamalar</b>",reply_markup=settings_menu(await get_settings(c.from_user.id)))

@router.callback_query(F.data=="clock")
async def clock(c:CallbackQuery):
    uid=c.from_user.id
    row=await get_settings(uid)
    if not row.get("session"):
        return await c.answer("Avval Telegram akkauntini ulang",show_alert=True)
    if row["clock_enabled"]:
        ok=await userbot.update_profile(uid,first_name=row.get("first_name") or "",last_name=row.get("last_name") or "")
        if not ok:
            return await c.answer("Ismni asl holiga qaytarib bo‘lmadi. Soat o‘chirilmagan.",show_alert=True)
        await set_value("clock_enabled",0,uid)
        notice="Soat o‘chirildi, ism tiklandi"
    else:
        await set_value("clock_enabled",1,uid)
        now=datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M")
        ok=await userbot.update_clock(uid,now)
        if not ok:
            await set_value("clock_enabled",0,uid)
            return await c.answer("Soatni yoqib bo‘lmadi. Ulanishni tekshiring.",show_alert=True)
        notice="Soat yoqildi"
    await show(c)
    await c.answer(notice)

@router.callback_query(F.data=="separator")
async def sep(c:CallbackQuery):
    row=await get_settings(c.from_user.id)
    await c.message.edit_text("🔣 Ajratgichni tanlang:",reply_markup=choices([(x,x) for x in ("|","•","—","⏰")],"sep",row["separator"]))
    await c.answer()

@router.callback_query(F.data.startswith("sep:"))
async def sep_set(c:CallbackQuery):
    uid=c.from_user.id
    await set_value("separator",c.data.split(":",1)[1],uid)
    row=await get_settings(uid)
    if row["clock_enabled"]: await userbot.update_clock(uid,datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M"))
    await show(c); await c.answer("Saqlandi")

@router.callback_query(F.data=="font")
async def font(c:CallbackQuery):
    row=await get_settings(c.from_user.id)
    await c.message.edit_text("🔢 Raqam shriftini tanlang:",reply_markup=choices([(v[0]+" — "+v[1],k) for k,v in FONTS.items()],"font",row["font_name"]))
    await c.answer()

@router.callback_query(F.data.startswith("font:"))
async def font_set(c:CallbackQuery):
    uid=c.from_user.id
    await set_value("font_name",c.data.split(":",1)[1],uid)
    row=await get_settings(uid)
    if row["clock_enabled"]: await userbot.update_clock(uid,datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M"))
    await show(c); await c.answer("Saqlandi")

@router.callback_query(F.data=="timezone")
async def timezone(c:CallbackQuery):
    items=[("🇺🇿 O‘zbekiston","Asia/Tashkent"),("🇰🇿 Qozog‘iston","Asia/Almaty"),("🇹🇷 Turkiya","Europe/Istanbul"),("🇷🇺 Moskva","Europe/Moscow"),("🇷🇺 Yekaterinburg","Asia/Yekaterinburg"),("🇺🇸 Nyu-York","America/New_York"),("🇺🇸 Los-Anjeles","America/Los_Angeles"),("🇬🇧 Buyuk Britaniya","Europe/London")]
    row=await get_settings(c.from_user.id)
    await c.message.edit_text("🌍 Vaqt mintaqasini tanlang:",reply_markup=choices(items,"tz",row["timezone"]))
    await c.answer()

@router.callback_query(F.data.startswith("tz:"))
async def timezone_set(c:CallbackQuery):
    uid=c.from_user.id; zone=c.data.split(":",1)[1]
    try: ZoneInfo(zone)
    except Exception: return await c.answer("Mintaqa noto‘g‘ri",show_alert=True)
    await set_value("timezone",zone,uid)
    row=await get_settings(uid)
    if row["clock_enabled"]: await userbot.update_clock(uid,datetime.now(ZoneInfo(zone)).strftime("%H:%M"))
    await show(c); await c.answer("Vaqt mintaqasi saqlandi")

@router.callback_query(F.data=="biofont")
async def bio_font_menu(c:CallbackQuery):
    row=await get_settings(c.from_user.id)
    options=[(label,key) for key,label in BIO_FONTS.items()]
    await c.message.edit_text("🔤 <b>Bio shriftini tanlang</b>\nTanlangan shrift avtomatik va qo‘lda yozilgan bio matniga qo‘llanadi:",reply_markup=choices(options,"biofont",row.get("bio_font","plain")))
    await c.answer()

@router.callback_query(F.data.startswith("biofont:"))
async def bio_font_set(c:CallbackQuery):
    uid=c.from_user.id
    font=c.data.split(":",1)[1]
    if font not in BIO_FONTS:
        return await c.answer("Shrift topilmadi",show_alert=True)
    row=await get_settings(uid)
    await set_value("bio_font",font,uid)
    if row.get("bio_enabled"):
        if not await refresh_bio(uid):
            await set_value("bio_font",row.get("bio_font") or "plain",uid)
            return await c.answer("Bio shriftini yangilab bo‘lmadi",show_alert=True)
    elif row.get("bio_text"):
        styled=apply_bio_font(row["bio_text"],font)
        if not await userbot.update_profile(uid,about=styled[:70]):
            await set_value("bio_font",row.get("bio_font") or "plain",uid)
            return await c.answer("Bio shriftini saqlab bo‘lmadi",show_alert=True)
    await show(c)
    await c.answer("Bio shrift saqlandi")

@router.callback_query(F.data=="bio")
async def bio_toggle(c:CallbackQuery):
    uid=c.from_user.id
    row=await get_settings(uid)
    if not row.get("session"):
        return await c.answer("Avval akkauntni ulang",show_alert=True)
    if row["bio_enabled"]:
        restored=await userbot.update_profile(uid,about=row.get("original_bio") or "")
        if not restored:
            return await c.answer("Asl bio tiklanmadi. Sanagich o‘chirilmagan.",show_alert=True)
        await set_value("bio_enabled",0,uid)
        notice="Bio sanagich o‘chirildi, asl bio tiklandi"
    else:
        items=json.loads(row["bio_templates"] or "[]")
        if not items:
            return await c.answer("Avval bio shablonini qo‘shing",show_alert=True)
        await set_value("bio_enabled",1,uid)
        if not await refresh_bio(uid):
            await set_value("bio_enabled",0,uid)
            return await c.answer("Bio yangilanmadi. Qayta urinib ko‘ring.",show_alert=True)
        notice="Bio sanagich yoqildi"
    await show(c)
    await c.answer(notice)

@router.callback_query(F.data.startswith("bioadd:"))
async def bio_add(c:CallbackQuery,state:FSMContext):
    uid=c.from_user.id; kind=c.data.split(":",1)[1]
    row=await get_settings(uid)
    if not row.get("session"): return await c.answer("Avval Telegram akkauntini ulang",show_alert=True)
    if len(json.loads(row["bio_templates"] or "[]")) >= 5:\n        return await c.answer("Ko‘pi bilan 5 ta bio shablon qo‘shish mumkin.",show_alert=True)\n    if kind=="custom":
        await state.set_state(Bio.template)
        await c.message.answer("Shablon va sanani yuboring:\n<code>🎂 Tug‘ilgan kunimgacha {days} kun qoldi | 2027-05-10</code>")
    elif kind=="birthday":
        await state.set_state(Bio.birthday)
        await c.message.answer("Tug‘ilgan kun sanangizni yuboring (YYYY-MM-DD). Masalan: <code>2000-05-10</code>")
    else:
        items=json.loads(row["bio_templates"] or "[]")
        defaults={
            "ramadan":{"type":"ramadan","template":"🌙 Ramazongacha {days} kun qoldi"},
            "newyear":{"type":"newyear","template":"🎆 Yangi yilgacha {days} kun qoldi"},
            "independence":{"type":"annual","month":9,"day":1,"template":"🇺🇿 Mustaqillikkacha {days} kun qoldi"}}
        if kind not in defaults: return await c.answer("Noma’lum shablon",show_alert=True)
        duplicate_type=defaults[kind]["type"]
        if any(x.get("type")==duplicate_type for x in items):
            return await c.answer("Bu turdagi shablon allaqachon qo‘shilgan",show_alert=True)
        items.append(defaults[kind])
        await set_value("bio_templates",json.dumps(items,ensure_ascii=False),uid)
        await set_value("bio_enabled",1,uid)
        await refresh_bio(uid)
        await c.message.edit_text("✅ Shablon qo‘shildi va bio avtomatik yangilanadi.",reply_markup=bio_templates(items))
    await c.answer()

@router.message(Bio.birthday)
async def birthday_save(m:Message,state:FSMContext):
    uid=m.from_user.id
    try:
        d=date.fromisoformat((m.text or "").strip())
        item={"type":"birthday","month":d.month,"day":d.day,"template":"🎂 Tug‘ilgan kunimgacha {days} kun qoldi"}
        row=await get_settings(uid); items=json.loads(row["bio_templates"] or "[]")
        items.append(item)
        await set_value("bio_templates",json.dumps(items,ensure_ascii=False),uid)
        await set_value("bio_enabled",1,uid); await refresh_bio(uid)
        await state.clear(); await m.answer("✅ Tug‘ilgan kun sanagichi qo‘shildi.")
    except Exception: await m.answer("Sana noto‘g‘ri. YYYY-MM-DD formatida yuboring.")

@router.message(Bio.template)
async def bio_save(m:Message,state:FSMContext):
    uid=m.from_user.id
    try:
        template,target=[x.strip() for x in (m.text or "").rsplit("|",1)]
        date.fromisoformat(target)
        if "{days}" not in template: raise ValueError()
        row=await get_settings(uid); items=json.loads(row["bio_templates"] or "[]")
        items.append({"type":"fixed","template":template,"date":target})
        await set_value("bio_templates",json.dumps(items,ensure_ascii=False),uid)
        await set_value("bio_enabled",1,uid); await refresh_bio(uid)
        await state.clear(); await m.answer("✅ Bio sanagichi saqlandi va yoqildi.")
    except Exception: await m.answer("Format xato. Namuna: 🎂 Tug‘ilgan kunimgacha {days} kun qoldi | 2027-05-10")

@router.callback_query(F.data=="biolist")
async def bio_list_callback(c:CallbackQuery):
    row=await get_settings(c.from_user.id); items=json.loads(row["bio_templates"] or "[]")
    labels={"ramadan":"Ramazon","newyear":"Yangi yil","annual":"Yillik sana","birthday":"Tug‘ilgan kun","fixed":"Maxsus sana"}
    lines=[f"• {labels.get(x.get('type'),'Bio')} — {x.get('template','')}" for x in items]
    await c.message.edit_text("📝 <b>Bio sanagichlar</b>\n"+("\n".join(lines) if lines else "Hozircha shablon yo‘q.")+"\n\nO‘chirish uchun pastdagi 🗑 tugmasini bosing.",reply_markup=bio_templates(items))
    await c.answer()

@router.callback_query(F.data.startswith("biodel:"))
async def bio_delete(c:CallbackQuery):
    uid=c.from_user.id
    row=await get_settings(uid)
    items=json.loads(row["bio_templates"] or "[]")
    try: index=int(c.data.split(":",1)[1])
    except ValueError: return await c.answer("Noto‘g‘ri tanlov",show_alert=True)
    if index<0 or index>=len(items): return await c.answer("Shablon topilmadi",show_alert=True)
    remaining=items[:index]+items[index+1:]
    if not remaining and row.get("session"):
        ok=await userbot.update_profile(uid,about=row.get("original_bio") or "")
        if not ok: return await c.answer("Bio asl holiga qaytmadi. Shablon o‘chirilmagan.",show_alert=True)
    await set_value("bio_templates",json.dumps(remaining,ensure_ascii=False),uid)
    if not remaining:
        await set_value("bio_enabled",0,uid)
    elif row.get("bio_enabled"):
        await refresh_bio(uid)
    await c.message.edit_text("📝 <b>Bio sanagichlar</b>\n"+("Shablonlar yo‘q." if not remaining else "Kerakli shablonni 🗑 tugmasi bilan o‘chiring."),reply_markup=bio_templates(remaining))
    await c.answer("Shablon o‘chirildi")

@router.message(Command("biolist"))
async def bio_list(m:Message):
    items=json.loads((await get_settings(m.from_user.id))["bio_templates"] or "[]")
    await m.answer("📝 Bio shablonlari: "+str(len(items)))

@router.message(Command("bioclear"))
async def bio_clear(m:Message):
    uid=m.from_user.id
    row=await get_settings(uid)
    if row.get("session"):
        ok=await userbot.update_profile(uid,about=row.get("original_bio") or "")
        if not ok: return await m.answer("❌ Asl bio tiklanmadi. Sanagichlar saqlab qolindi.")
    await set_value("bio_templates","[]",uid)
    await set_value("bio_enabled",0,uid)
    await m.answer("🧹 Bio sanagichlar tozalandi.")
