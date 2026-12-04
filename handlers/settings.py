import json
from datetime import date,datetime
from zoneinfo import ZoneInfo
from aiogram import Router,F
from aiogram.filters import Command
from aiogram.fsm.state import State,StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import Message,CallbackQuery
from config import ADMIN_ID
from db import get_settings,set_value
from keyboards import settings_menu,choices,back
from fonts import FONTS
from services.userbot import userbot
router=Router()
class Bio(StatesGroup): template=State()
def owner(uid): return uid==ADMIN_ID
async def show(c): await c.message.edit_text("⚙️ <b>Sozlamalar</b>",reply_markup=settings_menu(await get_settings()))
@router.callback_query(F.data=="clock")
async def clock(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 row=await get_settings(); enabled=0 if row["clock_enabled"] else 1; await set_value("clock_enabled",enabled)
 if enabled: await userbot.update_clock(datetime.now(ZoneInfo(row["timezone"])).strftime("%H:%M"))
 await show(c); await c.answer("Soat yoqildi" if enabled else "Soat o‘chirildi")
@router.callback_query(F.data=="separator")
async def sep(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await c.message.edit_text("🔣 Ajratgichni tanlang:",reply_markup=choices([(x,x) for x in ("|","•","—","⏰")],"sep")); await c.answer()
@router.callback_query(F.data.startswith("sep:"))
async def sep_set(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await set_value("separator",c.data.split(":",1)[1]); await show(c); await c.answer("Saqlandi")
@router.callback_query(F.data=="font")
async def font(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await c.message.edit_text("🔢 Raqam shriftini tanlang:",reply_markup=choices([(v[0]+" — "+v[1],k) for k,v in FONTS.items()],"font")); await c.answer()
@router.callback_query(F.data.startswith("font:"))
async def font_set(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await set_value("font_name",c.data.split(":",1)[1]); await show(c); await c.answer("Saqlandi")
@router.callback_query(F.data=="timezone")
async def timezone(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 items=[("🇺🇿 O‘zbekiston","Asia/Tashkent"),("🇰🇿 Qozog‘iston","Asia/Almaty"),("🇹🇷 Turkiya","Europe/Istanbul"),("🇷🇺 Moskva","Europe/Moscow"),("🇷🇺 Yekaterinburg","Asia/Yekaterinburg"),("🇺🇸 Nyu-York","America/New_York"),("🇺🇸 Los-Anjeles","America/Los_Angeles"),("🇬🇧 Buyuk Britaniya","Europe/London")]
 await c.message.edit_text("🌍 Vaqt mintaqasini tanlang:",reply_markup=choices(items,"tz")); await c.answer()
@router.callback_query(F.data.startswith("tz:"))
async def timezone_set(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 await set_value("timezone",c.data.split(":",1)[1]); await show(c); await c.answer("Vaqt mintaqasi saqlandi")
@router.callback_query(F.data=="bio")
async def bio_toggle(c:CallbackQuery):
 if not owner(c.from_user.id): return await c.answer("Ruxsat yo‘q",show_alert=True)
 row=await get_settings(); enabled=0 if row["bio_enabled"] else 1; await set_value("bio_enabled",enabled)
 await c.message.edit_text("📝 Bio sanagich "+("yoqildi" if enabled else "o‘chirildi")+".\n\nSanagich qo‘shish uchun /bioadd yuboring. Namuna:\n<code>🎂 Tug‘ilgan kunimgacha {days} kun qoldi | 2027-05-10</code>",reply_markup=back()); await c.answer()
@router.message(Command("bioadd"))
async def bio_add(m:Message,state:FSMContext):
 if not owner(m.from_user.id): return
 await state.set_state(Bio.template); await m.answer("Shablonni yuboring:\n<code>🎂 Tug‘ilgan kunimgacha {days} kun qoldi | 2027-05-10</code>\n{days} avtomatik almashtiriladi.")
@router.message(Bio.template)
async def bio_save(m:Message,state:FSMContext):
 if not owner(m.from_user.id): return
 try:
  template,target=[x.strip() for x in (m.text or "").rsplit("|",1)]; date.fromisoformat(target)
  if "{days}" not in template: raise ValueError()
  row=await get_settings(); items=json.loads(row["bio_templates"] or "[]"); items.append({"template":template,"date":target})
  await set_value("bio_templates",json.dumps(items,ensure_ascii=False)); await set_value("bio_enabled",1); await state.clear()
  await m.answer("✅ Bio sanagichi saqlandi va yoqildi.")
 except Exception: await m.answer("❌ Format xato. Namuna: 🎂 Tug‘ilgan kunimgacha {days} kun qoldi | 2027-05-10")
@router.message(Command("biolist"))
async def bio_list(m:Message):
 if not owner(m.from_user.id): return
 row=await get_settings(); items=json.loads(row["bio_templates"] or "[]")
 if not items: return await m.answer("Hozircha bio sanagichlar yo‘q.")
 text="📝 <b>Bio sanagichlar</b>\n"+"\n".join(f"{i+1}. {x['template']} — {x['date']}" for i,x in enumerate(items))
 await m.answer(text+"\n\nHammasini tozalash: /bioclear")
@router.message(Command("bioclear"))
async def bio_clear(m:Message):
 if not owner(m.from_user.id): return
 await set_value("bio_templates","[]"); await set_value("bio_enabled",0); await m.answer("🧹 Bio sanagichlar tozalandi.")
