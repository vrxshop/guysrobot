from aiohttp import web
import os
import logging
from crypto_pay_api import verify_webhook_signature
from db import supabase
from config import CRYPTOBOT_TOKEN

async def handle(request):
    return web.Response(text="Bot is running!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    app.router.add_post("/cryptobot/webhook", cryptobot_webhook)
    runner = web.AppRunner(app)
    await runner.setup()
    # Render сам подставит нужный порт в переменную PORT
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"Web server started on port {port}")
    
async def cryptobot_webhook(request):
    # 1. Получаем сырые данные и подпись
    raw_body = await request.read()
    signature = request.headers.get("crypto-pay-api-signature")

    # 2. Проверяем, что запрос реально от CryptoBot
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
        user_id = int(invoice["payload"])  # мы передавали туда ID юзера
        amount_paid = float(invoice["amount"])
        
        # Сумма к зачислению (убираем нашу наценку 4%)
        amount_to_credit = round(amount_paid / 1.04, 2)
        
        # 5. Начисляем баланс в Supabase
        # Например, вызываем SQL-функцию или делаем update
        # supabase.rpc("add_balance", {"p_user_id": user_id, "p_amount": amount_to_credit}).execute()
        
        print(f"💰 Получена оплата от {user_id} на {amount_to_credit} USDT")

    return web.Response(text="ok")