# handlers/deeplink.py
from aiogram import Router, F
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils import upsert_user
from handlers.rep_list import send_rep_list

router = Router()

# 1. Обработка deep-link (переход по ссылке из /и)
@router.message(CommandStart(deep_link=True), F.chat.type == "private")
async def start_deeplink(message: Message, command: CommandObject):
    upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)

    payload = command.args or ""
    if payload.startswith("reps"):
        try:
            target_id = int(payload[4:])
        except ValueError:
            await message.answer("❌ Некорректная ссылка.")
            return
        await send_rep_list(message, target_id, page=1, filter_type="all")
    else:
        # Если payload есть, но не тот — кидаем в обычное меню
        await start_plain(message)

# 2. Кнопки главного меню
def get_main_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Создать сделку • комиссия 3%", callback_data="menu_create_deal"),
    )
    builder.row(
        InlineKeyboardButton(text="🔗 Мой профиль", callback_data="menu_profile"),
    )
    builder.row(
        InlineKeyboardButton(text="🛠 Поддержка", callback_data="menu_support"),
    )
    builder.row(
        InlineKeyboardButton(text="🚀 Дополнительно", callback_data="menu_extra"),
        InlineKeyboardButton(text="🚀 Наши проекты", callback_data="menu_projects"),
    )
    return builder.as_markup()

# 3. Обычный /start (без ссылки)
@router.message(CommandStart(), F.chat.type == "private")
async def start_plain(message: Message):
    user_id = message.from_user.id
    upsert_user(user_id, message.from_user.username, message.from_user.first_name)
    
    text = (
        "<b>ДОБРО ПОЖАЛОВАТЬ В BSG АВТОГАРАНТ</b>\n\n"
        "Безопасное сопровождение сделок между участниками.\n"
        "Комиссия сервиса: 3%\n\n"
        f"Ваш ID: <code>{user_id}</code>\n\n"
        "⬇️ Выберите действие ниже."
    )
    
    # Отправляем красиво: текст + кнопки под ним
    await message.answer(
        text=text,
        reply_markup=get_main_menu_kb(),
        parse_mode="HTML"
    )