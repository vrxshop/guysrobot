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

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

async def main():
    # Запускаем веб-сервер (если он у тебя есть)
    await start_web_server()
    
    # Настройка бота и диспетчера
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    
    # Подключение всех роутеров
    from handlers import rep, info, start, broadcast, deeplink, rep_list_cb, menu_cb, admin_panel, deals, chat_guard, autopost
    dp.include_router(rep.router)
    dp.include_router(info.router)
    dp.include_router(start.router)
    dp.include_router(broadcast.router)
    dp.include_router(deeplink.router)
    dp.include_router(rep_list_cb.router)
    dp.include_router(menu_cb.router)
    dp.include_router(admin_panel.router)
    dp.include_router(deals.router)
    dp.include_router(autopost.router)
    dp.include_router(chat_guard.router) # Этот всегда последним

    # ================= ФОНОВАЯ ЗАДАЧА АВТОПОСТИНГА =================
    async def autopost_worker():
        while True:
            try:
                now = datetime.datetime.now(datetime.timezone.utc)
                res = supabase.table("autoposts").select("*").eq("is_active", True).execute()
                logging.info(f"🔄 Автопостинг: найдено активных конфигов: {len(res.data)}")
                
                for conf in res.data:
                    last_sent = conf.get("last_sent_at")
                    interval = conf["interval_minutes"]
                    
                    logging.info(f"⏱ Конфиг ID {conf['id']} (Интервал {interval}м). last_sent_at: {last_sent}")
                    
                    should_send = False
                    if not last_sent:
                        should_send = True
                        logging.info("👉 Отправляем: last_sent_at пустой")
                    else:
                        last_dt = datetime.datetime.fromisoformat(last_sent.replace("Z", "+00:00"))
                        diff = (now - last_dt).total_seconds()
                        logging.info(f"⏳ Прошло секунд: {diff} из {interval * 60}")
                        
                        if diff >= (interval * 60):
                            should_send = True
                            logging.info("👉 Отправляем: прошло достаточно времени")
                            
                    if should_send:
                        logging.info("🚀 Отправка сообщения в группы...")
                        
                        # Берем чаты из конфига, если их нет - пропускаем
                        target_chats = conf.get("target_chats", [])
                        if not target_chats:
                            logging.warning(f"⚠️ В конфиге {conf['id']} не выбраны чаты для постинга!")
                            continue # Пропускаем этот конфиг
                            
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
                                logging.info(f"✅ Успешно отправлено в {chat_id}")
                            except Exception as e:
                                logging.error(f"❌ Ошибка автопостинга в {chat_id}: {e}")
                        
                        # Обновляем время последней отправки
                        supabase.table("autoposts").update({"last_sent_at": now.isoformat()}).eq("id", conf["id"]).execute()
            except Exception as e:
                logging.error(f"Критическая ошибка в автопостинге: {e}")
                
            await asyncio.sleep(60)

    # Запускаем фоновую задачу перед polling
    asyncio.create_task(autopost_worker())

    # Запускаем бота
    logging.info("Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())