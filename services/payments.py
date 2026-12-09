# services/payments.py
from config import CRYPTOBOT_TOKEN, XROCKET_KEY
from crypto_pay_api import CryptoPayAsync, CryptoPayConfig
from aiorocket2 import xRocketClient
from db import supabase
import aiohttp

async def create_cryptobot_invoice(amount_usdt: float, user_id: int):
    cfg = CryptoPayConfig(token=CRYPTOBOT_TOKEN)
    async with CryptoPayAsync(cfg) as cp:
        invoice_amount = round(amount_usdt * 1.04, 2)
        
        invoice = await cp.create_invoice(
            asset="USDT",
            amount=invoice_amount,
            description=f"Пополнение баланса (ID: {user_id})",
            payload=str(user_id),
            expires_in=900
        )
        
        # СОХРАНЯЕМ В БД, чтобы вебхук знал, сколько начислить
        supabase.table("invoices").insert({
            "invoice_id": str(invoice["invoice_id"]),
            "user_id": user_id,
            "amount_to_credit": amount_usdt,
            "status": "pending"
        }).execute()
        
        return invoice["pay_url"], invoice["invoice_id"], invoice_amount

async def create_xrocket_invoice(amount_usdt: float, user_id: int):
    invoice_amount = round(amount_usdt * 1.04, 2)
    
    url = "https://pay.api.xrocket.exchange/api/v1/invoices"
    headers = {
        "Authorization": f"Bearer {XROCKET_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    payload = {
        "priceAmount": str(invoice_amount),
        "priceCurrency": "USDT",
        "description": f"Пополнение баланса (ID: {user_id})",
        "expiresIn": 900000,
        "callback": {
            "payload": {"user_id": user_id}
        }
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload, headers=headers) as resp:
            # xRocket возвращает 200 или 201 при успехе
            if resp.status not in (200, 201):
                error_text = await resp.text()
                raise Exception(f"xRocket API error: {error_text}")
            
            data = await resp.json()
            pay_url = data["links"]["telegramBotLink"]
            invoice_id = data["id"]
            
            # СОХРАНЯЕМ В БД, чтобы вебхук знал, сколько начислить
            supabase.table("invoices").insert({
                "invoice_id": str(invoice_id),
                "user_id": user_id,
                "amount_to_credit": amount_usdt,
                "status": "pending"
            }).execute()
            
            return pay_url, invoice_id, invoice_amount
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload, headers=headers) as resp:
            if resp.status not in (200, 201):
                error_text = await resp.text()
                raise Exception(f"xRocket API error: {error_text}")
            
            data = await resp.json()
            pay_url = data["links"]["telegramBotLink"]  # или data["links"]["webLink"]
            invoice_id = data["id"]
            return pay_url, invoice_id, invoice_amount