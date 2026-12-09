# keep_alive.py
from aiohttp import web
import logging
from crypto_pay_api import verify_webhook_signature
from db import supabase
from config import CRYPTOBOT_TOKEN
import hmac
import hashlib
import time
from config import XROCKET_WEBHOOK_SECRET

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

async def xrocket_webhook(request):
    raw_body = await request.read()
    signature = request.headers.get("Signature")
    version = request.headers.get("Signature-Version")
    timestamp = request.headers.get("Signature-Timestamp")

    # 1. Проверка обязательных заголовков
    if not signature or version != "v1" or not timestamp:
        return web.Response(status=401, text="missing headers")

    # 2. Защита от replay-атак (окно 5 минут)
    if abs(time.time() * 1000 - int(timestamp)) > 5 * 60 * 1000:
        return web.Response(status=401, text="stale timestamp")

    # 3. Вычисление подписи
    signed_string = f"{timestamp}.".encode() + raw_body
    expected = hmac.new(
        XROCKET_WEBHOOK_SECRET.encode(),
        signed_string,
        hashlib.sha256
    ).hexdigest()

    # 4. Сравнение (constant-time)
    if not hmac.compare_digest(expected, signature):
        return web.Response(status=401, text="invalid signature")

    # 5. Обработка события
    data = await request.json()
    if data.get("type") == "invoice" and data.get("data", {}).get("event") == "invoice_status_changed":
        invoice = data["data"]["invoice"]
        if invoice.get("status") == "paid":
            invoice_id = str(invoice["id"])
            user_id = int(invoice["callback"]["payload"]["user_id"])  # мы передавали user_id в payload

            # Проверка, не обработан ли уже
            res = supabase.table("invoices").select("status, amount_to_credit").eq("invoice_id", invoice_id).execute()
            if res.data and res.data[0]["status"] != "paid":
                amount = float(res.data[0]["amount_to_credit"])
                supabase.rpc("add_balance", {"p_user_id": user_id, "p_amount": amount}).execute()
                supabase.table("invoices").update({"status": "paid"}).eq("invoice_id", invoice_id).execute()

                # Уведомление пользователю
                from main import bot
                try:
                    await bot.send_message(user_id, f"✅ Счет оплачен, средства зачислены на ваш баланс! +{amount:.2f} USDT")
                except Exception:
                    pass

    return web.Response(text="ok")

# 3. Запуск сервера
async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    # ДОБАВЛЯЕМ МАРШРУТ ДЛЯ ВЕБХУКА:
    app.router.add_post("/cryptobot/webhook", cryptobot_webhook) 
    app.router.add_post("/xrocket/webhook", xrocket_webhook)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    import os
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"Web server started on port {port}")