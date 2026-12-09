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
        InlineKeyboardButton(text="➕ Пополнить", callback_data="noop"),
        InlineKeyboardButton(text="💼 Вывести", callback_data="noop")
    )
    builder.row(InlineKeyboardButton(text="🧾 Активные чеки", callback_data="noop"))
    builder.row(
        InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_profile"),
        InlineKeyboardButton(text="🏠 Меню", callback_data="menu_back")
    )
    return builder.as_markup()


# --- ОБРАБОТЧИКИ ---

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
    deposit = float(user.get("deposit", 0))
    
    text = (
        "👤 <b>МОЙ ПРОФИЛЬ</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"👤 Пользователь: {username}\n"
        f"💰 Баланс: {deposit:.2f} USDT\n"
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
    
    deposit = float(user.get("deposit", 0))
    
    # Используем HTML тег <blockquote> для цитаты
    text = (
        "💼 <b>КОШЕЛЁК BSG</b>\n\n"
        f"💰 Баланс: {deposit:.2f} USDT\n"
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
    
@router.callback_query(F.data == "menu_withdraw")
async def start_withdraw(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Withdraw.waiting_amount)
    await cb.message.edit_text("💸 Введите сумму для вывода (USDT):")
    await cb.answer()

@router.message(Withdraw.waiting_amount)
async def process_withdraw_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip())
    except ValueError:
        await message.reply("❌ Введите число.")
        return
    
    # Создаём заявку
    supabase.table("withdrawals").insert({
        "user_id": message.from_user.id,
        "amount": amount,
        "status": "pending"
    }).execute()
    
    # Уведомляем админа
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=f"✅ Отправить чек {amount} USDT",
            callback_data=f"approve_wd:{message.from_user.id}:{amount}"
        )
    ]])
    await message.bot.send_message(
        ADMIN_ID,
        f"📤 Новая заявка на вывод\n"
        f"👤 User: {message.from_user.id} (@{message.from_user.username})\n"
        f"💰 Сумма: {amount:.2f} USDT",
        reply_markup=kb
    )
    
    await message.reply("✅ Заявка создана. Ожидайте подтверждения.")
    await state.clear()

@router.callback_query(F.data.startswith("approve_wd:"))
async def admin_approve(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("Нет доступа.", show_alert=True)
        return
    
    _, user_id, amount = cb.data.split(":")
    user_id = int(user_id)
    amount = float(amount)
    
    # Здесь ты создаёшь чек вручную (через свой кошелёк / CryptoBot вручную)
    # и вставляешь ссылку сюда:
    CHECK_LINK = "https://t.me/CryptoBot?start=XXXXX"  # <-- вставляешь вручную
    
    # Отправляем пользователю
    await cb.bot.send_message(
        user_id,
        f"✅ Ваша заявка на вывод {amount:.2f} USDT одобрена.\n"
        f"💳 Получите средства: {CHECK_LINK}"
    )
    
    # Обновляем статус
    supabase.table("withdrawals").update({"status": "approved"}).eq("user_id", user_id).eq("amount", amount).eq("status", "pending").execute()
    
    await cb.message.edit_text(cb.message.text + "\n\n✅ Чек отправлен.")
    await cb.answer("Готово")