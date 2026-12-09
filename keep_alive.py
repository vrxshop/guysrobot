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
    raw_body = await request.read()
    signature = request.headers.get("crypto-pay-api-signature")

    # Проверка подписи
    if not verify_webhook_signature(
    token=CRYPTOBOT_TOKEN,
    raw_body=raw_body,
    signature_header=signature
    ):
        return web.Response(status=403, text="Invalid signature")

    data = await request.json()
    
    if data.get("update_type") == "invoice_paid":
        invoice = data["payload"]
        invoice_id = str(invoice["invoice_id"])
        user_id = int(invoice["payload"])

        # Ищем счет в БД (защита от дублей)
        res = supabase.table("invoices").select("status, amount_to_credit").eq("invoice_id", invoice_id).execute()
        
        if res.data and res.data[0]["status"] != "paid":
            amount_to_credit = float(res.data[0]["amount_to_credit"])

            # Начисляем баланс через SQL-функцию
            supabase.rpc("add_balance", {
                "p_user_id": user_id,
                "p_amount": amount_to_credit
            }).execute()

            # Помечаем счет оплаченным
            supabase.table("invoices").update({"status": "paid"}).eq("invoice_id", invoice_id).execute()
            logging.info(f"💰 Начислено {amount_to_credit} USDT юзеру {user_id}")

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