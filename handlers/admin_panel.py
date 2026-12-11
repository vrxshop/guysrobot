from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from db import supabase
from config import ADMIN_ID
from utils import get_user_row

router = Router()

# Состояния для админа (ожидание чека)
class AdminWithdrawAction(StatesGroup):
    waiting_check = State()
    waiting_reject_reason = State()

# ================= ПАНЕЛЬ ВЫВОДОВ =================

@router.message(Command("withdrawals"))
async def cmd_withdrawals(message: Message):
    if message.from_user.id != ADMIN_ID: return
    
    # Ищем все заявки в статусе pending
    res = supabase.table("withdrawals").select("*").eq("status", "pending").execute()
    if not res.data:
        await message.answer("Нет активных заявок на вывод.")
        return
        
    kb = InlineKeyboardBuilder()
    for wd in res.data:
        user = get_user_row(wd["user_id"]) or {}
        uname = f"@{user.get('username')}" if user.get("username") else str(wd["user_id"])
        kb.row(InlineKeyboardButton(
            text=f"Заявка #{wd['request_number']} • {wd['amount']} USDT ({uname})",
            callback_data=f"admin_view_wd:{wd['request_number']}"
        ))
        
    await message.answer("💼 <b>Активные заявки на вывод:</b>\nВыберите заявку:", reply_markup=kb.as_markup(), parse_mode="HTML")

@router.callback_query(F.data.startswith("admin_view_wd:"))
async def admin_view_wd(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    req_number = int(cb.data.split(":")[1])
    
    res = supabase.table("withdrawals").select("*").eq("request_number", req_number).execute()
    if not res.data: return
    wd = res.data[0]
    
    user = get_user_row(wd["user_id"]) or {}
    username = f"@{user.get('username')}" if user.get("username") else "—"
    method = wd.get("method", "Неизвестно")
    
    text = (
        f"📤 <b>Новая заявка на вывод #{req_number}</b>\n"
        f"👤 Юзер: {username} (<code>{wd['user_id']}</code>)\n"
        f"💰 Сумма: {wd['amount']:.2f} USDT\n"
        f"📊 Способ: {method}"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_wd:{req_number}"),
        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_wd:{req_number}")
    ]])
    
    await cb.message.answer(text, reply_markup=kb, parse_mode="HTML")
    await cb.answer()

# ================= ПОДТВЕРЖДЕНИЕ ВЫВОДА =================

@router.callback_query(F.data.startswith("approve_wd:"))
async def admin_approve(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID: return
    req_number = int(cb.data.split(":")[1])
    
    await state.update_data(req_number=req_number)
    await state.set_state(AdminWithdrawAction.waiting_check)
    await cb.message.reply(f"📝 Отправь мне в чат чек (ссылку или текст) для заявки #{req_number}.")
    await cb.answer()

@router.message(AdminWithdrawAction.waiting_check)
async def process_admin_check(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    req_number = data.get("req_number")
    
    check_text = message.text
    if not check_text: return
    
    res = supabase.table("withdrawals").select("user_id, amount").eq("request_number", req_number).execute()
    if not res.data: return
    user_id = res.data[0]["user_id"]
    amount = res.data[0]["amount"]
    
    await message.bot.send_message(user_id, f"✅ Ваша заявка на вывод #{req_number} ({amount} USDT) одобрена.\n💳 Получите средства: {check_text}")
    supabase.table("withdrawals").update({"status": "approved"}).eq("request_number", req_number).execute()
    await message.reply("✅ Чек отправлен!")
    await state.clear()

# ================= ОТКЛОНЕНИЕ ВЫВОДА =================

@router.callback_query(F.data.startswith("reject_wd:"))
async def admin_reject(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID: return
    req_number = int(cb.data.split(":")[1])
    
    await state.update_data(req_number=req_number)
    await state.set_state(AdminWithdrawAction.waiting_reject_reason)
    await cb.message.reply(f"📝 Напиши причину отмены для заявки #{req_number}.")
    await cb.answer()

@router.message(AdminWithdrawAction.waiting_reject_reason)
async def process_reject_reason(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    req_number = data.get("req_number")
    reason = message.text
    
    res = supabase.table("withdrawals").select("user_id, amount").eq("request_number", req_number).execute()
    if not res.data: return
    user_id = res.data[0]["user_id"]
    amount = float(res.data[0]["amount"])
    
    # Возвращаем баланс
    supabase.rpc("add_balance", {"p_user_id": user_id, "p_amount": amount}).execute()
    
    # Обновляем статус
    supabase.table("withdrawals").update({"status": "rejected", "cancel_reason": reason}).eq("request_number", req_number).execute()
    
    await message.bot.send_message(
        user_id,
        f"❌ Ваша заявка на вывод #{req_number} на сумму {amount:.2f} USDT отклонена.\n"
        f"📝 Причина: {reason}\n"
        f"💰 Средства возвращены на ваш баланс."
    )
    await message.reply("✅ Заявка отклонена, средства возвращены пользователю.")
    await state.clear()