from aiogram.types import InlineKeyboardMarkup,InlineKeyboardButton
def main_menu():
 return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚙️ Sozlamalar",callback_data="settings")],[InlineKeyboardButton(text="ℹ️ Yordam",callback_data="help")]])
def back(target="settings"):
 return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga",callback_data=target)]])
def settings_menu(u):
 return InlineKeyboardMarkup(inline_keyboard=[
  [InlineKeyboardButton(text="🕒 Ismda soat: "+("🟢" if u["clock_enabled"] else "⚪️"),callback_data="clock")],
  [InlineKeyboardButton(text="🔣 Ajratgich",callback_data="separator"),InlineKeyboardButton(text="🔢 Shrift",callback_data="font")],
  [InlineKeyboardButton(text="🌍 Vaqt mintaqasi",callback_data="timezone")],
  [InlineKeyboardButton(text="📝 Bio sanagich: "+("🟢" if u["bio_enabled"] else "⚪️"),callback_data="bio")],
  [InlineKeyboardButton(text="⬅️ Bosh menyu",callback_data="home")]])
def choices(items,prefix):
 return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label,callback_data=f"{prefix}:{value}")] for label,value in items]+[[InlineKeyboardButton(text="⬅️ Orqaga",callback_data="settings")]])
