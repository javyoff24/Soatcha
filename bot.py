import asyncio
import logging
import os
from pathlib import Path

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, Message, CallbackQuery
from aiogram import BaseMiddleware
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, ADMIN_ID
from db import init_db, close_db, is_user_banned, acquire_bot_poll_lock, release_bot_poll_lock
from handlers import start, settings, connect, autoreply, inline, api_keys
from handlers import admin
from services.clock import clock_loop
from services.bio import bio_loop
from services.userbot import userbot
from miniapp import setup_miniapp_routes, miniapp_index, landing_page

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)


async def maintain_polling_lock(connection, dispatcher):
    """Keep the PostgreSQL session lock alive and stop polling if it is lost."""
    while True:
        await asyncio.sleep(25)
        try:
            await connection.fetchval("select 1")
        except Exception:
            log.exception("Telegram polling lock connection was lost; stopping polling")
            await dispatcher.stop_polling()
            return


class BanMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get('event_from_user') or getattr(event, 'from_user', None)
        if user and user.id != ADMIN_ID and await is_user_banned(user.id):
            if isinstance(event, Message):
                await event.answer('🚫 Ushbu xizmatdan foydalanishingiz vaqtincha cheklangan.')
            elif isinstance(event, CallbackQuery):
                await event.answer('🚫 Ushbu xizmatdan foydalanishingiz cheklangan.', show_alert=True)
            return None
        return await handler(event, data)


async def health(request):
    return web.json_response({"status": "ok", "service": "Soatcha"})


async def main():
    await init_db()

    bot = Bot(
        BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_routers(start.router, settings.router, connect.router, autoreply.router, admin.router, inline.router, api_keys.router)
    dp.message.outer_middleware(BanMiddleware())
    dp.callback_query.outer_middleware(BanMiddleware())
    await bot.set_my_commands([
        BotCommand(command="start", description="Bosh menyu"),
        BotCommand(command="settings", description="Sozlamalar"),
        BotCommand(command="autoreply", description="Auto Reply sozlamalari"),
        BotCommand(command="logout", description="Ulanishni uzish"),
        BotCommand(command="resend", description="Yangi tasdiqlash kodi so‘rash"),
        BotCommand(command="format", description="Kodni qanday kiritish"),
        BotCommand(command="admin", description="Admin panel (faqat admin)"),
        BotCommand(command="adminusers", description="Foydalanuvchilar (faqat admin)"),
        BotCommand(command="apikey", description="MCP uchun API kalit yaratish"),
        BotCommand(command="apikeys", description="API kalitlarni ko‘rish va bekor qilish"),
    ])

    app = web.Application()
    bot_info = await bot.get_me()
    app["bot_username"] = bot_info.username
    setup_miniapp_routes(
        app,
        BOT_TOKEN,
        str(Path(__file__).resolve().parent / "webapp" / "index.html"),
    )
    app.router.add_get("/", landing_page)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "10000")))
    await site.start()

    polling_lock = None
    lock_heartbeat = None
    tasks = []
    try:
        # Render may briefly overlap old/new instances during a deploy. Hold a
        # session-level PostgreSQL lock so only one process polls Telegram.
        log.info("Waiting for the single-instance Telegram polling lock")
        polling_lock = await acquire_bot_poll_lock()
        log.info("Acquired Telegram polling lock; restoring connected accounts")
        await userbot.restore_all()
        lock_connection, _lock_transaction = polling_lock
        lock_heartbeat = asyncio.create_task(maintain_polling_lock(lock_connection, dp))
        tasks = [
            asyncio.create_task(clock_loop()),
            asyncio.create_task(bio_loop()),
        ]
        await dp.start_polling(bot)
    finally:
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        if lock_heartbeat:
            lock_heartbeat.cancel()
            await asyncio.gather(lock_heartbeat, return_exceptions=True)
        await userbot.close()
        if polling_lock is not None:
            try:
                await release_bot_poll_lock(polling_lock)
            except Exception:
                log.exception("Could not release Telegram polling lock cleanly")
        await close_db()
        await bot.session.close()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
