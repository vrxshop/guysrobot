# main.py
import asyncio
import logging
from aiogram import Bot, Dispatcher
from config import BOT_TOKEN
from keep_alive import start_web_server
from handlers import rep, info, start, broadcast, deeplink, rep_list_cb, menu_cb, chat_guard
from handlers import deals
from handlers import admin_panel

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

async def main():
    logging.basicConfig(level=logging.INFO)
    
    # 1. Запускаем веб-сервер для Render и UptimeRobot
    await start_web_server()  
    dp.include_router(rep.router)          # группа: +реп/-реп
    dp.include_router(info.router)         # группа: /и
    dp.include_router(deeplink.router)     # личка: /start с payload
    dp.include_router(rep_list_cb.router)  # личка: callback-кнопки
    dp.include_router(start.router)        # личка: обычный /start
    dp.include_router(menu_cb.router)    
    dp.include_router(broadcast.router)    # личка: /broadcast
    dp.include_router(deals.router)
    dp.include_router(admin_panel.router)  
    dp.include_router(chat_guard.router)    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())