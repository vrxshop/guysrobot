from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from db import supabase
from config import ADMIN_ID
from services.payments import create_cryptobot_invoice, create_xrocket_invoice
from utils import get_user_row

router = Router()

# ================= СОСТОЯНИЯ =================
class Withdraw(StatesGroup):
    waiting_amount = State()
    
class Topup(StatesGroup):
    waiting_amount = State()

# ================= НАСТРОЙКИ ССЫЛОК =================
URL_TERMS = "https://google.com"
URL_RULES = "https://google.com"
URL_FAQ = "https://google.com"
URL_ARBITRAGE = "https://google.com"
URL_FORBIDDEN = "https://google.com"
URL_PG_LOBBY = "https://google.com"
URL_PROFILE_RULES = "https://google.com"

# ================= КЛАВИАТУРЫ =================
def get_main_menu_kb():
    from handlers.deeplink import get_main_menu_kb as get_main
    return get_main()

def get_back_to_main_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu_back"))
    return builder.as_markup()

def get_projects_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔗 PG LOBBY", url=URL_PG_LOBBY))
    builder.row(InlineKeyboardButton(text="🏠 Меню", callback_data="menu_back"))
    return builder.as_markup()

def get_profile_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="💼 Кошелёк", callback_data="menu_wallet"))
    builder.row(InlineKeyboardButton(text="🚀 Мои сделки", callback_data="menu_deals"))
    builder.row(InlineKeyboardButton(text="🔗 Правила", url=URL_PROFILE_RULES))
    builder.row(InlineKeyboardButton(text="⬅️ В меню", callback_data="menu_back"))
    return builder.as_markup()

def get_deals_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="👤 В профиль", callback_data="menu_profile"))
    return builder.as_markup()

def get_wallet_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="➕ Пополнить", callback_data="topup_choice"),
        InlineKeyboardButton(text="💼 Вывести", callback_data="withdraw_choice")
    )
    builder.row(InlineKeyboardButton(text="🧾 Активные чеки", callback_data="noop"))
    builder.row(
        InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_profile"),
        InlineKeyboardButton(text="🏠 Меню", callback_data="menu_back")
    )
    return builder.as_markup()

# ================= ОБЩИЕ ОБРАБОТЧИКИ =================
@router.callback_query(F.data == "menu_back")
async def cb_back(cb: CallbackQuery):
    user_id = cb.from_user.id
    text = (
        "<b>ДОБРО ПОЖАЛОВАТЬ В BSG АВТОГАРАНТ</b>\n\n"
        "Безопасное сопровождение сделок между участниками.\n"
        "Комиссия сервиса: 3%\n\n"
        f"Ваш ID: <code>{user_id}</code>\n\n"
        "⬇️ Выберите действие ниже."
    )
    await cb.message.edit_text(text=text, reply_markup=get_main_menu_kb(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "menu_support")
async def cb_support(cb: CallbackQuery):
    await cb.message.edit_text(text="Поддержка 24/7 @chatodm", reply_markup=get_back_to_main_kb())
    await cb.answer()

@router.callback_query(F.data == "menu_extra")
async def cb_extra(cb: CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📖 Пользовательское соглашение", url=URL_TERMS))
    builder.row(InlineKeyboardButton(text="📄 Правила", url=URL_RULES))
    builder.row(InlineKeyboardButton(text="❓ FAQ", url=URL_FAQ))
    builder.row(InlineKeyboardButton(text="⚖️ Арбитраж", url=URL_ARBITRAGE))
    builder.row(InlineKeyboardButton(text="🛡 Запрещённые сделки", url=URL_FORBIDDEN))
    builder.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu_back"))
    await cb.message.edit_text(text="⭐️ Дополнительно", reply_markup=builder.as_markup())
    await cb.answer()

@router.callback_query(F.data == "menu_projects")
async def cb_projects(cb: CallbackQuery):
    text = "🧩 <b>BSG PORTAL</b>\nНебольшое портал-бот пространство для наших проектов.\nЖми кнопку ниже 👇"
    await cb.message.edit_text(text=text, reply_markup=get_projects_kb(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "menu_profile")
async def cb_profile(cb: CallbackQuery):
    user_id = cb.from_user.id
    user = get_user_row(user_id) or {}
    username = f"@{user.get('username')}" if user.get("username") else "Не указан"
    balance = float(user.get("balance", 0))
    
    text = (
        "👤 <b>МОЙ ПРОФИЛЬ</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"👤 Пользователь: {username}\n"
        f"💰 Баланс: {balance:.2f} USDT\n"
        "⭐️ Подписка: не активна\n\n\n"
        "Здесь можно управлять аккаунтом, балансом и сделками."
    )
    await cb.message.edit_text(text=text, reply_markup=get_profile_kb(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "menu_deals")
async def cb_deals(cb: CallbackQuery):
    user_id = cb.from_user.id
    # Ищем сделки, где юзер создатель или партнер
    res = supabase.table("deals").select("*").or_(f"creator_id.eq.{user_id},partner_id.eq.{user_id}").order("created_at", desc=True).limit(10).execute()
    
    if not res.data:
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="👤 В профиль", callback_data="menu_profile"))
        await cb.message.edit_text("📁 <b>Мои сделки</b>\n\nПока что у вас нет сделок.", reply_markup=kb.as_markup(), parse_mode="HTML")
        return
    
    kb = InlineKeyboardBuilder()
    for deal in res.data:
        status_emoji = "⚪"
        if deal["status"] == "completed": status_emoji = "🟢"
        elif deal["status"] == "cancelled": status_emoji = "🔴"
        elif deal["status"] == "dispute": status_emoji = "⚖️"
        
        kb.row(InlineKeyboardButton(
            text=f"{deal['deal_code'][:8]}... • {deal['amount']} USDT {status_emoji}",
            callback_data=f"my_deal:{deal['deal_code']}"
        ))
    kb.row(InlineKeyboardButton(text="👤 В профиль", callback_data="menu_profile"))
    
    await cb.message.edit_text("📁 <b>Мои сделки</b>\n\nВыберите сделку из списка:", reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data.startswith("my_deal:"))
async def cb_my_deal_view(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    user_id = cb.from_user.id
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    if not res.data: return
    deal = res.data[0]
    
    # Получаем юзернеймы
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    from utils import get_user_row
    buyer = get_user_row(buyer_id) or {}
    seller = get_user_row(seller_id) if seller_id else {}
    
    buyer_name = f"@{buyer.get('username')}" if buyer.get("username") else f"ID {buyer_id}"
    seller_name = (f"@{seller.get('username')}" if seller.get("username") else f"ID {seller_id}") if seller_id else "—"
    
    # Определяем статус на русском
    status_text = "Истекала"
    if deal["status"] == "completed": status_text = "Завершена"
    elif deal["status"] == "cancelled": status_text = "Отменена"
    elif deal["status"] == "dispute": status_text = "Арбитраж"
    elif deal["status"] == "resolved_buyer":
        status_text = "Вы выиграли" if user_id == buyer_id else "Вы проиграли"
    elif deal["status"] == "resolved_seller":
        status_text = "Вы выиграли" if user_id == seller_id else "Вы проиграли"
    elif deal["status"] == "resolved_split":
        status_text = "Завершена (50/50)"
    elif deal["status"] in ["waiting_partner", "waiting_payment"]:
        status_text = "Истекла"
        
    display_status = status_text
    if status_text == "Завершена": display_status = "Завершена — условия выполнены"
    
    # --- БЕЗОПАСНЫЙ РАСЧЕТ ТЕКСТА КОМИССИИ ---
    comm_percent = deal['commission_percent']
    if comm_percent == 100:
        comm_text = "Покупатель"
    elif comm_percent == 0:
        comm_text = "Продавец"
    else:
        partner_percent = 100 - comm_percent
        comm_text = f"Покупатель {comm_percent}% / Продавец {partner_percent}%"

    # --- ФОРМИРОВАНИЕ ТЕКСТА ---
    text = (
        f"📄 Сделка <code>{deal_code}</code>\n"
        f"📌 Статус: <b>{display_status}</b>\n\n"
        f"📋 <b>Карточка сделки:</b>\n\n"
        f"👤 Покупатель: {buyer_name}\n"
        f"👤 Продавец: {seller_name}\n"
        f"💰 Сумма: {deal['amount']:.2f} USDT\n"
        f"⚖️ Комиссия: {deal['amount'] * 0.03:.2f} USDT\n"
        f"💳 Комиссию платит: {comm_text}\n\n"
        f"📝 Условия и правила:\n{deal['terms']}"
    )
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Назад к списку", callback_data="menu_deals"))
    kb.row(InlineKeyboardButton(text="👤 В профиль", callback_data="menu_profile"))
    
    await cb.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "menu_wallet")
async def cb_wallet(cb: CallbackQuery):
    user_id = cb.from_user.id
    user = get_user_row(user_id) or {}
    balance = float(user.get("balance", 0))
    
    text = (
        "💼 <b>КОШЕЛЁК BSG</b>\n\n"
        f"💰 Баланс: {balance:.2f} USDT\n"
        "➕ Пополнено: 0 USDT\n"
        "➖ Выведено: 0 USDT\n\n"
        "<blockquote>Пополняйте баланс через доступные способы и используйте средства для безопасных сделок.</blockquote>"
    )
    await cb.message.edit_text(text=text, reply_markup=get_wallet_kb(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "noop")
async def cb_noop(cb: CallbackQuery):
    await cb.answer("В разработке...", show_alert=True)

# ================= ПОПОЛНЕНИЕ =================
@router.callback_query(F.data == "topup_choice")
async def cb_topup_choice(cb: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="💵 CryptoBot", callback_data="topup_method:cryptobot"),
        InlineKeyboardButton(text="💵 xRocket", callback_data="topup_method:xrocket")
    )
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_wallet"))
    await cb.message.edit_text("➕ <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n\nВыберите удобный способ пополнения.", reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data.startswith("topup_method:"))
async def cb_topup_method(cb: CallbackQuery):
    method = cb.data.split(":")[1]
    method_name = "CryptoPay" if method == "cryptobot" else "xRocket"
    
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="💵 5 USDT", callback_data=f"topup_amt:{method}:5"),
        InlineKeyboardButton(text="💵 10 USDT", callback_data=f"topup_amt:{method}:10"),
        InlineKeyboardButton(text="💵 25 USDT", callback_data=f"topup_amt:{method}:25"),
    )
    kb.row(
        InlineKeyboardButton(text="💵 50 USDT", callback_data=f"topup_amt:{method}:50"),
        InlineKeyboardButton(text="💵 100 USDT", callback_data=f"topup_amt:{method}:100"),
    )
    kb.row(InlineKeyboardButton(text="✍️ Ввести сумму", callback_data=f"topup_custom:{method}"))
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_wallet"))
    
    await cb.message.edit_text(
        f"➕ <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n\nСпособ: {method_name}\nВыберите сумму в USDT или введите свою.\nДоступный диапазон: 1 – 500000 USDT",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await cb.answer()

@router.callback_query(F.data.startswith("topup_amt:"))
async def cb_topup_amount(cb: CallbackQuery):
    _, method, amount_str = cb.data.split(":")
    amount = float(amount_str)
    user_id = cb.from_user.id
    
    await cb.message.edit_text("⏳ Создаем счет...")
    try:
        if method == "cryptobot":
            pay_url, inv_id, total_amount = await create_cryptobot_invoice(amount, user_id)
            method_name = "CryptoPay"
        else:
            pay_url, inv_id, total_amount = await create_xrocket_invoice(amount, user_id)
            method_name = "xRocket"
            
        text = (
            "➕ Пополнение\n\n🧾 <b>Счёт создан</b>\n\n"
            f"Способ: {method_name}\n"
            f"🎯 Зачислим на баланс: {amount:.2f} USDT\n"
            f"💳 К оплате (с комиссией 4%): {total_amount:.2f} USDT\n"
            f"🧾 ID: <code>{inv_id}</code>\n\n"
            "Нажмите «Оплатить». Автопроверка будет идти 15 минут."
        )
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="💳 Оплатить", url=pay_url))
        kb.row(InlineKeyboardButton(text="⬇️ В кошелек", callback_data="menu_wallet"))
        await cb.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    except Exception as e:
        await cb.message.edit_text(f"❌ Ошибка при создании счета: {e}\nПопробуйте позже.")
    await cb.answer()

@router.callback_query(F.data.startswith("topup_custom:"))
async def cb_topup_custom(cb: CallbackQuery, state: FSMContext):
    method = cb.data.split(":")[1]
    await state.update_data(method=method)
    await state.set_state(Topup.waiting_amount)
    method_name = "CryptoPay" if method == "cryptobot" else "xRocket"
    text = (
        "➕ <b>Пополнение</b>\n\n"
        f"Способ: {method_name}\n"
        "✍️ Введите сумму пополнения в USDT\n\n"
        "Допустимо: 1 – 500000 USDT\nПример: 12 или 12.50\n\nОтправьте сообщение с суммой."
    )
    await cb.message.edit_text(text, parse_mode="HTML")
    await cb.answer()

@router.message(Topup.waiting_amount)
async def process_custom_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip())
        if amount < 1 or amount > 500000:
            raise ValueError
    except ValueError:
        await message.reply("❌ Пожалуйста, введите корректное число от 1 до 500000.")
        return

    data = await state.get_data()
    method = data.get("method", "cryptobot")
    user_id = message.from_user.id
    status_msg = await message.reply("⏳ Создаем счет...")
    
    try:
        if method == "cryptobot":
            pay_url, inv_id, total_amount = await create_cryptobot_invoice(amount, user_id)
            method_name = "CryptoPay"
        else:
            pay_url, inv_id, total_amount = await create_xrocket_invoice(amount, user_id)
            method_name = "xRocket"
            
        text = (
            "➕ Пополнение\n\n🧾 <b>Счёт создан</b>\n\n"
            f"Способ: {method_name}\n"
            f"🎯 Зачислим на баланс: {amount:.2f} USDT\n"
            f"💳 К оплате (с комиссией 4%): {total_amount:.2f} USDT\n"
            f"🧾 ID: <code>{inv_id}</code>\n\n"
            "Нажмите «Оплатить». Автопроверка будет идти 15 минут."
        )
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="💳 Оплатить", url=pay_url))
        kb.row(InlineKeyboardButton(text="⬇️ В кошелек", callback_data="menu_wallet"))
        await status_msg.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    except Exception as e:
        await status_msg.edit_text(f"❌ Ошибка при создании счета: {e}")
    await state.clear()

# ================= ВЫВОД СРЕДСТВ =================
@router.callback_query(F.data == "withdraw_choice")
async def cb_withdraw_choice(cb: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="💵 CryptoPay", callback_data="withdraw_method:cryptobot"),
        InlineKeyboardButton(text="💵 xRocket", callback_data="withdraw_method:xrocket")
    )
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_wallet"))
    await cb.message.edit_text("💸 <b>ВЫВОД СРЕДСТВ</b>\n\nВыберите удобный способ вывода.", reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data.startswith("withdraw_method:"))
async def start_withdraw(cb: CallbackQuery, state: FSMContext):
    method = cb.data.split(":")[1]
    method_name = "CryptoPay" if method == "cryptobot" else "xRocket"
    
    await state.update_data(withdraw_method=method_name)
    await state.set_state(Withdraw.waiting_amount)
    
    await cb.message.edit_text(
        "💸 <b>ВЫВОД СРЕДСТВ</b>\n\n"
        "Введите сумму в USDT, которую хотите вывести:\n"
        "Пример: 12 или 12.50\n"
        "Доступный диапазон: 1 – 500000 USDT",
        parse_mode="HTML"
    )
    await cb.answer()

@router.message(Withdraw.waiting_amount)
async def process_withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip())
        if amount < 1 or amount > 500000:
            raise ValueError
    except ValueError:
        await message.reply("❌ Введите корректную сумму в диапазоне от 1 до 500000 USDT.")
        return
    
    data = await state.get_data()
    method_name = data.get("withdraw_method", "Неизвестно")
    user_id = message.from_user.id
    username = message.from_user.username or "нет_юза"
    
    user = get_user_row(user_id) or {}
    current_balance = float(user.get("balance", 0))
    
    if amount > current_balance:
        await message.reply(f"❌ Недостаточно средств. Ваш баланс: {current_balance:.2f} USDT.")
        return
    
    supabase.table("users").update({"balance": current_balance - amount}).eq("user_id", user_id).execute()
    
    try:
        res = supabase.table("withdrawals").insert({
            "user_id": user_id,
            "amount": amount,
            "username": username,
            "method": method_name,
            "status": "pending"
        }).execute()
        req_number = res.data[0]["request_number"]
    except Exception as e:
        supabase.table("users").update({"balance": current_balance}).eq("user_id", user_id).execute()
        await message.reply(f"❌ Ошибка базы данных: {e}")
        await state.clear()
        return
    
    await message.reply(f"✅ Заявка на вывод #{req_number} создана на сумму {amount:.2f} USDT.\nСредства заморожены до подтверждения.")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_wd:{req_number}"),
        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_wd:{req_number}")
    ]])
    
    await message.bot.send_message(
        ADMIN_ID,
        f"📤 <b>Новая заявка на вывод #{req_number}</b>\n"
        f"👤 Юзер: @{username} (<code>{user_id}</code>)\n"
        f"💰 Сумма: {amount:.2f} USDT\n"
        f"📊 Способ: {method_name}",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await state.clear()

# ================= АДМИН: ПОДТВЕРЖДЕНИЕ =================

@router.message(AdminWithdraw.waiting_check)
async def process_admin_check(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    req_number = data.get("req_number")
    
    if not req_number:
        await message.reply("❌ Ошибка: номер заявки не найден.")
        await state.clear()
        return
    
    check_text = message.text
    if not check_text: return
    
    try:
        res = supabase.table("withdrawals").select("user_id, amount").eq("request_number", req_number).execute()
        if not res.data: 
            await message.reply("❌ Заявка не найдена.")
            await state.clear()
            return
        user_id = res.data[0]["user_id"]
        amount = res.data[0]["amount"]
        
        await message.bot.send_message(user_id, f"✅ Ваша заявка на вывод #{req_number} ({amount} USDT) одобрена.\n💳 Получите средства: {check_text}")
        supabase.table("withdrawals").update({"status": "approved"}).eq("request_number", req_number).execute()
        await message.reply("✅ Чек отправлен!")
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")
    await state.clear()

# ================= АДМИН: ОТКЛОНЕНИЕ =================

@router.message(AdminWithdraw.waiting_reject_reason)
async def process_reject_reason(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    req_number = data.get("req_number")
    reason = message.text
    
    if not req_number:
        await message.reply("❌ Ошибка: номер заявки не найден.")
        await state.clear()
        return

    try:
        res = supabase.table("withdrawals").select("user_id, amount").eq("request_number", req_number).execute()
        if not res.data:
            await message.reply("❌ Заявка не найдена.")
            await state.clear()
            return
        user_id = res.data[0]["user_id"]
        amount = float(res.data[0]["amount"])
        
        supabase.rpc("add_balance", {"p_user_id": user_id, "p_amount": amount}).execute()
        supabase.table("withdrawals").update({"status": "rejected", "cancel_reason": reason}).eq("request_number", req_number).execute()
        
        await message.bot.send_message(
            user_id,
            f"❌ Ваша заявка на вывод #{req_number} на сумму {amount:.2f} USDT отклонена.\n"
            f"📝 Причина: {reason}\n"
            f"💰 Средства возвращены на ваш баланс."
        )
        await message.reply("✅ Заявка отклонена, средства возвращены.")
    except Exception as e:
        await message.reply(f"❌ Ошибка: {e}")
    await state.clear()