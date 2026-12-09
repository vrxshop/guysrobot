# keep_alive.py
from aiohttp import web
import logging
from crypto_pay_api import verify_webhook_signature
from db import supabase
from config import CRYPTOBOT_TOKEN

# 1. Обработчик пингов от UptimeRobot
async def handle(request):
    return web.Response(text="Bot is running!")

# 2. Обработчик вебхуков от CryptoBot (ТОТ САМЫЙ ШАГ 5)
async def cryptobot_webhook(request):
    # 1. Получаем сырые данные и подпись
    raw_body = await request.read()
    signature = request.headers.get("crypto-pay-api-signature")

    # 2. Проверяем подпись (именованные аргументы!)
    if not verify_webhook_signature(
        token=CRYPTOBOT_TOKEN,
        raw_body=raw_body,
        signature_header=signature
    ):
        return web.Response(status=403, text="Invalid signature")

    # 3. Парсим JSON
    data = await request.json()
    
    # 4. Если это событие "счёт оплачен"
    if data.get("update_type") == "invoice_paid":
        invoice = data["payload"]
        invoice_id = str(invoice["invoice_id"])
        user_id = int(invoice["payload"])

        # 5. Ищем счет в БД (защита от дублей)
        res = supabase.table("invoices").select("status, amount_to_credit").eq("invoice_id", invoice_id).execute()
        
        if res.data and res.data[0]["status"] != "paid":
            amount_to_credit = float(res.data[0]["amount_to_credit"])

            # 6. Начисляем баланс через SQL-функцию
            supabase.rpc("add_balance", {
                "p_user_id": user_id,
                "p_amount": amount_to_credit
            }).execute()

            # 7. Помечаем счет оплаченным
            supabase.table("invoices").update({"status": "paid"}).eq("invoice_id", invoice_id).execute()
            logging.info(f"💰 Начислено {amount_to_credit} USDT юзеру {user_id}")

            # 8. ОТПРАВЛЯЕМ УВЕДОМЛЕНИЕ ПОЛЬЗОВАТЕЛЮ
            try:
                # Импортируем bot локально, чтобы избежать циклического импорта
                from main import bot 
                await bot.send_message(
                    chat_id=user_id, 
                    text="✅ Счет оплачен, средства зачислены на ваш баланс!"
                )
            except Exception as e:
                logging.error(f"Ошибка при отправке уведомления пользователю {user_id}: {e}")

    # Всегда возвращаем 200 OK, чтобы платёжка не спамила повторными запросами
    return web.Response(text="ok")

# 3. Запуск сервера
async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    # ДОБАВЛЯЕМ МАРШРУТ ДЛЯ ВЕБХУКА:
    app.router.add_post("/cryptobot/webhook", cryptobot_webhook) 
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    import os
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"Web server started on port {port}")