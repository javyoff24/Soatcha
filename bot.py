import asyncio
import logging
import os
from pathlib import Path

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, ADMIN_ID
from db import init_db, close_db
from handlers import start, settings, connect, autoreply
from services.clock import clock_loop
from services.bio import bio_loop
from services.userbot import userbot
from miniapp import setup_miniapp_routes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


async def health(request):
    return web.json_response({"status": "ok", "service": "Soatcha"})


async def main():
    await init_db()

    bot = Bot(
        BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_routers(start.router, settings.router, connect.router, autoreply.router)
    await userbot.restore_all()

    await bot.set_my_commands([
        BotCommand(command="start", description="Bosh menyu"),
        BotCommand(command="settings", description="Sozlamalar"),
        BotCommand(command="bioadd", description="Bio sanagich qo‘shish"),
        BotCommand(command="biolist", description="Bio sanagichlar"),
        BotCommand(command="bioclear", description="Bio sanagichlarni tozalash"),
        BotCommand(command="autoreply", description="Auto Reply sozlamalari"),
        BotCommand(command="logout", description="Ulanishni uzish"),
        BotCommand(command="resend", description="Yangi tasdiqlash kodi so‘rash"),
        BotCommand(command="format", description="Kodni qanday kiritish"),
        BotCommand(command="admin", description="Admin panel (faqat admin)"),
        BotCommand(command="adminusers", description="Foydalanuvchilar (faqat admin)"),
    ])

    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    setup_miniapp_routes(
        app,
        BOT_TOKEN,
        str(Path(__file__).resolve().parent / "webapp" / "index.html"),
    )
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(app_runner=runner, host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
    await site.start()

    tasks = [
        asyncio.create_task(clock_loop()),
        asyncio.create_task(bio_loop()),
    ]
    try:
        await dp.start_polling(bot)
    finally:
        for task in tasks:
            task.cancel()
        await userbot.close()
        await close_db()
        await bot.session.close()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
