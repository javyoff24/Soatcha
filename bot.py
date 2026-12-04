import asyncio,logging
from aiogram import Bot,Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import BotCommand,Message
from aiogram.fsm.storage.memory import MemoryStorage
from config import BOT_TOKEN,ADMIN_ID
from db import init_db
from handlers import start,settings,connect
from services.clock import clock_loop
from services.bio import bio_loop
from services.userbot import userbot
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(name)s: %(message)s")
async def main():
 await init_db()
 bot=Bot(BOT_TOKEN,default=DefaultBotProperties(parse_mode=ParseMode.HTML))
 dp=Dispatcher(storage=MemoryStorage())
 dp.include_routers(start.router,settings.router,connect.router)
 await bot.set_my_commands([BotCommand(command="start",description="Bosh menyu"),BotCommand(command="settings",description="Sozlamalar"),BotCommand(command="bioadd",description="Bio sanagich qo‘shish"),BotCommand(command="biolist",description="Bio sanagichlar"),BotCommand(command="bioclear",description="Bio sanagichlarni tozalash"),BotCommand(command="logout",description="Ulanishni uzish")])
 tasks=[asyncio.create_task(clock_loop()),asyncio.create_task(bio_loop())]
 try: await dp.start_polling(bot)
 finally:
  for task in tasks: task.cancel()
  await userbot.close()
  await bot.session.close()
if __name__=="__main__": asyncio.run(main())
