# handlers/deeplink.py
from aiogram import Router, F
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils import upsert_user
from handlers.rep_list import send_rep_list

router = Router()

# 1. Обработка deep-link (переход по ссылке из /и)
# handlers/deeplink.py
from aiogram import Router, F
from aiogram.filters import CommandStart, CommandObject
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils import upsert_user
from handlers.rep_list import send_rep_list
from db import supabase

router = Router()

@router.message(CommandStart(deep_link=True), F.chat.type == "private")
async def start_deeplink(message: Message, command: CommandObject):
    upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)

    payload = command.args or ""
    
    # --- ОБРАБОТКА ССЫЛОК НА СДЕЛКИ ---
    if payload.startswith("deal_"):
        deal_code = payload[5:] # отрезаем "deal_"
        
        # Ищем сделку в БД
        res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
        if not res.data:
            await message.answer("❌ Сделка не найдена или уже отменена.")
            return
            
        deal = res.data[0]
        
        if deal["creator_id"] == message.from_user.id:
            await message.answer("❌ Вы не можете принять свою же сделку.")
            return
            
        if deal["status"] != "waiting_partner":
            await message.answer("❌ Эта сделка уже принята или отменена.")
            return
            
        # Рассчитываем комиссию для отображения
        comm_money = deal["amount"] * 0.03
        # Партнер платит ту часть, которую не платит создатель
        partner_comm_percent = 100 - deal["commission_percent"]
        my_part_money = comm_money * (partner_comm_percent / 100)
        
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="✅ Принять сделку", callback_data=f"deal_accept:{deal_code}"))
        kb.row(InlineKeyboardButton(text="⬅️ В меню", callback_data="menu_back"))
        
        text = (
            "📩 <b>Приглашение в сделку</b>\n\n"
            f"Код сделки: <code>{deal_code}</code>\n"
            f"Ваша роль: {'Продавец' if deal['creator_role'] == 'buyer' else 'Покупатель'}\n"
            f"Сумма сделки: {deal['amount']:.2f} USDT\n\n"
            f"Комиссия сервиса: 3%\n"
            f"Комиссия делится: вы {partner_comm_percent}%, другая сторона {deal['commission_percent']}%\n"
            f"Комиссия в деньгах: всего {comm_money:.2f} USDT, ваша часть {my_part_money:.2f} USDT\n\n"
            f"Условия сделки:\n{deal['terms']}\n\n"
            "Нажмите «Принять сделку», если согласны."
        )
        
        await message.answer(text, reply_markup=kb.as_markup(), parse_mode="HTML")
        return

    # --- ОБРАБОТКА ССЫЛОК НА РЕПУТАЦИЮ ---
    elif payload.startswith("reps"):
        try:
            target_id = int(payload[4:])
        except ValueError:
            await message.answer("❌ Некорректная ссылка.")
            return
        await send_rep_list(message, target_id, page=1, filter_type="all")
        return
        
    # --- ЕСЛИ ПЕЙЛОАД НЕ ИЗВЕСТЕН ---
    else:
        # Если payload есть, но он не подошел ни под один вариант, 
        # просто показываем главное меню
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