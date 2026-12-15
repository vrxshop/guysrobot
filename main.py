import asyncio
import logging
import datetime
from aiogram import Bot, Dispatcher
from aiogram.types import InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from db import supabase
from config import BOT_TOKEN
from OP import REQUIRED_CHATS
from keep_alive import start_web_server
from handlers import moderation

# Глобальные переменные (без дублей!)
bot = Bot(BOT_TOKEN)
dp = Dispatcher()

# ================= ФОНОВАЯ ЗАДАЧА АВТОПОСТИНГА =================
async def autopost_worker():
    while True:
        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            res = supabase.table("autoposts").select("*").eq("is_active", True).execute()
            
            for conf in res.data:
                last_sent = conf.get("last_sent_at")
                interval = conf["interval_minutes"]
                target_chats = conf.get("target_chats", [])
                
                if not target_chats:
                    continue # Пропускаем, если чаты не выбраны
                
                should_send = False
                if not last_sent:
                    should_send = True
                else:
                    last_dt = datetime.datetime.fromisoformat(last_sent.replace("Z", "+00:00"))
                    diff = (now - last_dt).total_seconds()
                    if diff >= (interval * 60):
                        should_send = True
                        
                if should_send:
                    logging.info(f"🚀 Отправка автопоста {conf['id']}...")
                    for chat_id in target_chats:
                        try:
                            kb = InlineKeyboardBuilder()
                            for btn in conf["buttons"]:
                                kb.row(InlineKeyboardButton(text=btn["text"], url=btn["url"]))
                            
                            markup = kb.as_markup() if conf["buttons"] else None
                            
                            if conf["file_type"] == "photo":
                                await bot.send_photo(chat_id, conf["file_id"], caption=conf["message_text"], reply_markup=markup, parse_mode="HTML")
                            elif conf["file_type"] == "video":
                                await bot.send_video(chat_id, conf["file_id"], caption=conf["message_text"], reply_markup=markup, parse_mode="HTML")
                            else:
                                await bot.send_message(chat_id, conf["message_text"], reply_markup=markup, parse_mode="HTML")
                        except Exception as e:
                            logging.error(f"❌ Ошибка автопостинга в {chat_id}: {e}")
                    
                    # Обновляем время
                    supabase.table("autoposts").update({"last_sent_at": now.isoformat()}).eq("id", conf["id"]).execute()
        except Exception as e:
            logging.error(f"Критическая ошибка в автопостинге: {e}")
            
        await asyncio.sleep(60)


async def main():
    # 1. Запускаем веб-сервер для Render
    await start_web_server()
    
    # 2. Подключаем роутеры В ПРАВИЛЬНОМ ПОРЯДКЕ
    from handlers import deeplink, start, rep, info, broadcast, rep_list_cb, menu_cb, admin_panel, deals, autopost, chat_guard
    
    # Сначала то, что ловит команды и deep-link
    dp.include_router(deeplink.router)  # <--- ВАЖНО: ДОЛЖЕН БЫТЬ ПЕРВЫМ
    dp.include_router(start.router)
    
    # Потом остальное
    dp.include_router(rep.router)
    dp.include_router(info.router)
    dp.include_router(broadcast.router)
    dp.include_router(rep_list_cb.router)
    dp.include_router(menu_cb.router)
    dp.include_router(admin_panel.router)
    dp.include_router(deals.router)
    dp.include_router(autopost.router)
    
    # Самым последним — сторожевой (чтобы не перехватывал команды)
    dp.include_router(chat_guard.router)
    dp.include_router(moderation.router)

    # 3. Запускаем фоновую задачу автопостинга
    asyncio.create_task(autopost_worker())

    # 4. Запускаем бота
    logging.info("🚀 Бот запущен и готов к работе!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())