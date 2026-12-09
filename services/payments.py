# services/payments.py
from config import CRYPTOBOT_TOKEN, XROCKET_KEY
from crypto_pay_api import CryptoPayAsync, CryptoPayConfig
from aiorocket2 import xRocketClient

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
        return invoice["pay_url"], invoice["invoice_id"], invoice_amount

async def create_xrocket_invoice(amount_usdt: float, user_id: int):
    client = xRocketClient(api_key=XROCKET_KEY)
    invoice_amount = round(amount_usdt * 1.04, 2)
    
    # xRocket API
    invoice = await client.create_invoice(
        amount=invoice_amount,
        min_payment=0,
        num_payments=1,
        currency="USDT",
        description=f"Пополнение баланса (ID: {user_id})"
    )
    return invoice.link, invoice.id, invoice_amount