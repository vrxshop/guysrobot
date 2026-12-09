from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from db import supabase
from config import ADMIN_ID
from services.payments import create_cryptobot_invoice, create_xrocket_invoice


router = Router()

class Withdraw(StatesGroup):
    waiting_amount = State()
    
class Topup(StatesGroup):
    waiting_amount = State()
    
class AdminWithdraw(StatesGroup):
    waiting_check = State()
    waiting_reject_reason = State()
    


# ==========================================
# НАСТРОЙКИ ССЫЛОК (МЕНЯЙ ТУТ)
# ==========================================
URL_TERMS = "https://google.com"          # Пользовательское соглашение
URL_RULES = "https://google.com"          # Правила
URL_FAQ = "https://google.com"            # FAQ
URL_ARBITRAGE = "https://google.com"      # Арбитраж
URL_FORBIDDEN = "https://google.com"      # Запрещённые сделки
URL_PG_LOBBY = "https://google.com"       # PG LOBBY
URL_PROFILE_RULES = "https://google.com"  # Правила в профиле
# ==========================================


# --- ФУНКЦИИ ДЛЯ КЛАВИАТУР ---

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


# --- ОБРАБОТЧИКИ ---

@router.callback_query(F.data == "withdraw_choice")
async def cb_withdraw_choice(cb: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="💵 CryptoPay", callback_data="withdraw_method:cryptobot"),
        InlineKeyboardButton(text="💵 xRocket", callback_data="withdraw_method:xrocket")
    )
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_wallet"))
    
    await cb.message.edit_text(
        "💸 <b>ВЫВОД СРЕДСТВ</b>\n\nВыберите удобный способ вывода.",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )
    await cb.answer()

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
    text = "Поддержка 24/7 @chatodm"
    await cb.message.edit_text(text=text, reply_markup=get_back_to_main_kb())
    await cb.answer()

@router.callback_query(F.data == "menu_extra")
async def cb_extra(cb: CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📖 Пользовательское соглашение", url=URL_TERMS))
    builder.row(InlineKeyboardButton(text="📄 Правила", url=URL_RULES))
    builder.row(InlineKeyboardButton(text="❓ FAQ", url=URL_FAQ))
    builder.row(InlineKeyboardButton(text="⚖️ Арбитраж (как вызвать / как проходит)", url=URL_ARBITRAGE))
    builder.row(InlineKeyboardButton(text="🛡 Запрещённые сделки", url=URL_FORBIDDEN))
    builder.row(InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu_back"))
    
    await cb.message.edit_text(text="⭐️ Дополнительно", reply_markup=builder.as_markup())
    await cb.answer()

@router.callback_query(F.data == "menu_projects")
async def cb_projects(cb: CallbackQuery):
    text = (
        "🧩 <b>BSG PORTAL</b>\n"
        "Небольшое портал-бот пространство для наших проектов.\n"
        "Жми кнопку ниже 👇"
    )
    await cb.message.edit_text(text=text, reply_markup=get_projects_kb(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "menu_profile")
async def cb_profile(cb: CallbackQuery):
    user_id = cb.from_user.id
    
    # Достаем данные из БД (используем функцию из utils)
    from utils import get_user_row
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
    text = (
        "📁 <b>Мои сделки</b>\n\n"
        "Пока что у вас нет сделок.\n"
        "Создайте первую сделку в меню — и она появится здесь."
    )
    await cb.message.edit_text(text=text, reply_markup=get_deals_kb(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data == "menu_wallet")
async def cb_wallet(cb: CallbackQuery):
    user_id = cb.from_user.id
    from utils import get_user_row
    user = get_user_row(user_id) or {}
    
    balance = float(user.get("balance", 0))
    
    # Используем HTML тег <blockquote> для цитаты
    text = (
        "💼 <b>КОШЕЛЁК BSG</b>\n\n"
        f"💰 Баланс: {balance:.2f} USDT\n"
        "➕ Пополнено: 0 USDT\n"
        "➖ Выведено: 0 USDT\n\n"
        "<blockquote>Пополняйте баланс через доступные способы и "
        "используйте средства для безопасных сделок.</blockquote>"
    )
    await cb.message.edit_text(text=text, reply_markup=get_wallet_kb(), parse_mode="HTML")
    await cb.answer()

# Заглушка для кнопок, которые пока не работают
@router.callback_query(F.data == "noop")
async def cb_noop(cb: CallbackQuery):
    await cb.answer("В разработке...", show_alert=True)
    
# 1. Ловим выбор метода и спрашиваем сумму
@router.callback_query(F.data.startswith("withdraw_method:"))
async def start_withdraw(cb: CallbackQuery, state: FSMContext):
    method = cb.data.split(":")[1] # "cryptobot" или "xrocket"
    method_name = "CryptoPay" if method == "cryptobot" else "xRocket"
    
    # Сохраняем метод в FSM
    await state.update_data(withdraw_method=method_name)
    await state.set_state(Withdraw.waiting_amount)
    
    await cb.message.edit_text(
        "💸 <b>ВЫВОД СРЕДСТВ</b>\n\n"
        "Введите сумму в USDT, которую хотите вывести:\n"
        "Пример: 12 или 12.50",
        parse_mode="HTML"
    )
    await cb.answer()

@router.message(Withdraw.waiting_amount)
async def process_withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip())
        if amount <= 0: raise ValueError
    except ValueError:
        await message.reply("❌ Пожалуйста, введите корректное число больше нуля.")
        return
    
    # Достаем способ вывода из FSM
    data = await state.get_data()
    method_name = data.get("withdraw_method", "Неизвестно")
    
    user_id = message.from_user.id
    username = message.from_user.username or "нет_юза"
    
    from utils import get_user_row
    user = get_user_row(user_id) or {}
    current_balance = float(user.get("balance", 0))
    
    if amount > current_balance:
        await message.reply(f"❌ Недостаточно средств. Ваш баланс: {current_balance:.2f} USDT.")
        return
    
    # Замораживаем баланс
    supabase.table("users").update({"balance": current_balance - amount}).eq("user_id", user_id).execute()
    
    # Создаем заявку
    try:
        res = supabase.table("withdrawals").insert({
            "user_id": user_id,
            "amount": amount,
            "username": username,
            "status": "pending"
            # Если у тебя в БД есть колонка для метода вывода, добавь сюда "method": method_name
        }).execute()
        
        req_number = res.data[0]["request_number"]
        
    except Exception as e:
        supabase.table("users").update({"balance": current_balance}).eq("user_id", user_id).execute()
        await message.reply(f"❌ Ошибка базы данных: {e}")
        await state.clear()
        return
    
    await message.reply(f"✅ Заявка на вывод #{req_number} создана на сумму {amount:.2f} USDT.\nСредства заморожены до подтверждения.")
    
    # Отправляем заявку админу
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

@router.callback_query(F.data.startswith("approve_wd:"))
async def admin_approve(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("У вас нет прав для этого действия.", show_alert=True)
        return
    
    # Достаем номер заявки из кнопки
    req_number = int(cb.data.split(":")[1])
    
    # Сохраняем в состояние и ждем чек
    await state.update_data(req_number=req_number)
    await state.set_state(AdminWithdraw.waiting_check)
    
    await cb.message.reply(f"📝 Отправь мне в чат чек (ссылку или текст) для заявки #{req_number}.")
    await cb.answer()

# 1. Выбор валюты
@router.callback_query(F.data == "topup_choice")
async def cb_topup_choice(cb: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="💵 CryptoBot", callback_data="topup_method:cryptobot"),
        InlineKeyboardButton(text="💵 xRocket", callback_data="topup_method:xrocket")
    )
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_wallet"))
    await cb.message.edit_text(
        "➕ <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n\nВыберите удобный способ пополнения.",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )
    await cb.answer()

# 2. Выбор суммы (после выбора валюты)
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
        f"➕ <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n\n"
        f"Способ: {method_name}\n"
        "Выберите сумму в USDT или введите свою.\n"
        "Доступный диапазон: 1 – 500000 USDT",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )
    await cb.answer()

# 3. Создание счета на выбранную сумму
@router.callback_query(F.data.startswith("topup_amt:"))
async def cb_topup_amount(cb: CallbackQuery):
    _, method, amount_str = cb.data.split(":")
    amount = float(amount_str)
    user_id = cb.from_user.id
    
    await cb.message.edit_text("⏳ Создаем счет...")
    
    try:
        if method == "cryptobot":
            # Убедись, что импорты create_cryptobot_invoice есть в начале файла
            pay_url, inv_id, total_amount = await create_cryptobot_invoice(amount, user_id)
            method_name = "CryptoPay"
        else:
            pay_url, inv_id, total_amount = await create_xrocket_invoice(amount, user_id)
            method_name = "xRocket"
            
        text = (
            "➕ Пополнение\n\n"
            "🧾 <b>Счёт создан</b>\n\n"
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
        # Если токен неверный или произошла ошибка, бот покажет ее тут
        await cb.message.edit_text(f"❌ Ошибка при создании счета: {e}\nПопробуйте позже.")
        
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

    # Достаем способ пополнения, который сохранили на предыдущем шаге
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
            "➕ Пополнение\n\n"
            "🧾 <b>Счёт создан</b>\n\n"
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
    
@router.callback_query(F.data.startswith("topup_custom:"))
async def cb_topup_custom(cb: CallbackQuery, state: FSMContext):
    method = cb.data.split(":")[1]
    
    # Запоминаем в состоянии (FSM), через какой способ пополняем
    await state.update_data(method=method)
    await state.set_state(Topup.waiting_amount)
    
    method_name = "CryptoPay" if method == "cryptobot" else "xRocket"
    
    text = (
        "➕ <b>Пополнение</b>\n\n"
        f"Способ: {method_name}\n"
        "✍️ Введите сумму пополнения в USDT\n\n"
        "Допустимо: 1 – 500000 USDT\n"
        "Пример: 12 или 12.50\n\n"
        "Отправьте сообщение с суммой."
    )
    await cb.message.edit_text(text, parse_mode="HTML")
    await cb.answer()

# --- ВЫВОД СРЕДСТВ ---

# 1. Запуск процесса вывода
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

# 2. Прием суммы и отправка заявки админу
@router.message(Withdraw.waiting_amount)
async def process_withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip())
        # Проверка диапазона
        if amount < 1 or amount > 500000:
            raise ValueError
    except ValueError:
        await message.reply("❌ Введите корректную сумму в диапазоне от 1 до 500000 USDT.")
        return
    
    user_id = message.from_user.id
    username = message.from_user.username or "нет_юза"
    
    # Создаём заявку в БД
    try:
        supabase.table("withdrawals").insert({
            "user_id": user_id,
            "amount": amount,
            "status": "pending"
        }).execute()
    except Exception as e:
        await message.reply(f"❌ Ошибка базы данных: {e}")
        await state.clear()
        return
    
    # Уведомляем админа (тебя)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=f"✅ Подтвердить вывод {amount} USDT",
            callback_data=f"approve_wd:{user_id}:{amount}"
        )
    ]])
    
    await message.bot.send_message(
        ADMIN_ID,
        f"📤 <b>Новая заявка на вывод</b>\n"
        f"👤 User: <code>{user_id}</code> (@{username})\n"
        f"💰 Сумма: {amount:.2f} USDT",
        reply_markup=kb,
        parse_mode="HTML"
    )
    
    await message.reply("✅ Заявка на вывод создана. Ожидайте подтверждения от администратора.")
    await state.clear()

# 3. Обработчик кнопки подтверждения от админа
@router.callback_query(F.data.startswith("approve_wd:"))
async def admin_approve(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID: return
    req_number = int(cb.data.split(":")[1])
    
    await state.update_data(req_number=req_number)
    await state.set_state(AdminWithdraw.waiting_check)
    await cb.message.reply(f"Отправь мне чек для заявки #{req_number}.")
    await cb.answer()
    
@router.message(AdminWithdraw.waiting_check)
async def process_admin_check(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    req_number = data.get("req_number")
    
    check_text = message.text
    if not check_text: return
    
    # Достаем инфу о заявке
    res = supabase.table("withdrawals").select("user_id, amount").eq("request_number", req_number).execute()
    if not res.data: return
    user_id = res.data[0]["user_id"]
    amount = res.data[0]["amount"]
    
    await message.bot.send_message(user_id, f"✅ Ваша заявка на вывод #{req_number} ({amount} USDT) одобрена.\n💳 Получите средства: {check_text}")
    supabase.table("withdrawals").update({"status": "approved"}).eq("request_number", req_number).execute()
    await message.reply("✅ Чек отправлен!")
    await state.clear()
    
@router.callback_query(F.data.startswith("reject_wd:"))
async def admin_reject(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID: return
    req_number = int(cb.data.split(":")[1])
    
    await state.update_data(req_number=req_number)
    await state.set_state(AdminWithdraw.waiting_reject_reason)
    await cb.message.reply(f"Напиши причину отмены для заявки #{req_number}.")
    await cb.answer()

@router.message(AdminWithdraw.waiting_reject_reason)
async def process_reject_reason(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    req_number = data.get("req_number")
    reason = message.text
    
    # Достаем инфу
    res = supabase.table("withdrawals").select("user_id, amount").eq("request_number", req_number).execute()
    if not res.data: return
    user_id = res.data[0]["user_id"]
    amount = float(res.data[0]["amount"])
    
    # Возвращаем баланс
    supabase.rpc("add_balance", {"p_user_id": user_id, "p_amount": amount}).execute()
    
    # Обновляем статус
    supabase.table("withdrawals").update({"status": "rejected", "cancel_reason": reason}).eq("request_number", req_number).execute()
    
    # Уведомляем юзера
    await message.bot.send_message(
        user_id,
        f"❌ Ваша заявка на вывод #{req_number} на сумму {amount:.2f} USDT отклонена.\n"
        f"📝 Причина: {reason}\n"
        f"💰 Средства возвращены на ваш баланс."
    )
    await message.reply("✅ Заявка отклонена, средства возвращены пользователю.")
    await state.clear()