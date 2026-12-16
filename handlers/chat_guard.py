# handlers/chat_guard.py
from aiogram import Router, F
from aiogram.types import Message, ChatJoinRequest, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
import logging

from db import supabase
from OP import REQUIRED_CHATS, PORTAL_BOT_LINK, BOT_LINK

router = Router()

# ================= СОХРАНЕНИЕ И ПРОВЕРКА ЗАЯВОК =================

@router.chat_join_request()
async def on_join_request(request: ChatJoinRequest):
    """Сохраняем заявку в базу данных, чтобы она не сбрасывалась при перезагрузке"""
    uid = request.from_user.id
    cid = request.chat.id
    try:
        supabase.table("pending_requests").insert({
            "user_id": uid,
            "chat_id": cid
        }).execute()
        logging.info(f"Заявка сохранена: user={uid}, chat={cid}")
    except Exception as e:
        logging.error(f"Ошибка сохранения заявки: {e}")

async def check_all_subscriptions(bot, user_id: int) -> bool:
    """Проверяет, подписан ли пользователь на все обязательные чаты (или подал заявки)"""
    # 1. Достаем заявки из БД
    res = supabase.table("pending_requests").select("chat_id").eq("user_id", user_id).execute()
    sent_requests = {row["chat_id"] for row in res.data}
    
    for chat in REQUIRED_CHATS:
        chat_id = chat["id"]
        
        try:
            # Проверяем реальный статус в Telegram
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
            if member.status in ["member", "administrator", "creator"]:
                continue # Пользователь уже в чате, всё ок
        except Exception as e:
            logging.error(f"Ошибка проверки {chat_id}: {e}")
            
        # Если он не участник, проверяем, подавал ли он заявку
        if chat_id not in sent_requests:
            return False # Нет ни подписки, ни заявки
            
    return True # Прошли все чаты

# ================= ОБРАБОТЧИК СООБЩЕНИЙ =================

# Ловим сообщения в группах, но НЕ команды (начинающиеся на /)
# Роутер должен быть подключен ПОСЛЕДНИМ в main.py
@router.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.text.startswith("/"),
    F.from_user.id != None,  # только сообщения от пользователей
    ~F.new_chat_members,      # не реагируем на вход новых участников
    ~F.left_chat_member,      # не реагируем на выход участников
    ~F.new_chat_title,        # не реагируем на смену названия
    ~F.new_chat_photo,        # не реагируем на смену аватарки
    ~F.pinned_message,        # не реагируем на закрепление
    ~F.group_chat_created,    # не реагируем на создание группы
    ~F.supergroup_chat_created,
    ~F.channel_chat_created,
    ~F.migrate_to_chat_id,
    ~F.migrate_from_chat_id,
)
async def check_user_in_chat(message: Message, bot):
    user_id = message.from_user.id
    
    if user_id == bot.id:
        return

    from config import ADMIN_IDS
    if user_id in ADMIN_IDS:
        return
        
        # --- ПРОВЕРКА ССЫЛОК ---
    text = message.text or message.caption or ""
    if "https://" in text:
        # Удаляем сообщение
        try:
            await message.delete()
        except Exception as e:
            logging.error(f"Не могу удалить сообщение: {e}")
        
        # Выдаём мут на 60 минут
        import datetime
        expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=60)
        try:
            await bot.restrict_chat_member(
                chat_id=message.chat.id,
                user_id=user_id,
                permissions={"can_send_messages": False, "can_send_media_messages": False, "can_send_polls": False, "can_send_other_messages": False, "can_add_web_page_previews": False},
                until_date=expires
            )
        except Exception as e:
            logging.error(f"Не могу замутить: {e}")
        
        # Сохраняем мут в БД
        from db import supabase
        supabase.table("mutes").insert({
            "user_id": user_id,
            "admin_id": bot.id,
            "reason": "Отправка ссылки (автомут)",
            "duration_minutes": 60,
            "expires_at": expires.isoformat(),
            "is_active": True
        }).execute()
        
        await message.answer(f"🔇 Пользователь @{message.from_user.username or user_id} замучен на 60 минут за отправку ссылки.")
        return
    # 1. Проверяем подписку
    is_subscribed = await check_all_subscriptions(bot, user_id)
    if is_subscribed:
        return

    # 2. Сначала пытаемся написать в ЛС (пока сообщение еще не удалено)
    sent_to_dm = False
    try:
        channels_list = "\n".join([f"- {c['title']}" for c in REQUIRED_CHATS])
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="Подписаться через бота", url=PORTAL_BOT_LINK))
        
        await bot.send_message(
            user_id,
            f"Ваше сообщение в «{message.chat.title}» удалено.\n\n"
            f"Чтобы продолжить писать в этом чате, вы должны состоять в:\n"
            f"{channels_list}\n\n"
            "Также откройте PORTAL и пройдите капчу.",
            reply_markup=kb.as_markup()
        )
        sent_to_dm = True
    except Exception as e:
        logging.warning(f"Не могу написать в ЛС {user_id}: {e}")

    # 3. Удаляем сообщение
    try:
        await message.delete()
    except Exception as e:
        logging.error(f"Не могу удалить сообщение. Бот админ? {e}")

    # 4. Если в ЛС написать не удалось — отвечаем в чат (новым сообщением, а не reply)
    if not sent_to_dm:
        try:
            link_text = f'<a href="{BOT_LINK}">напишите боту в личку /start</a>'
            await message.answer(
                f"Ваше сообщение удалено. Чтобы вы смогли писать в чат, {link_text}",
                parse_mode="HTML"
            )
        except Exception as ex:
            logging.error(f"Не могу ответить в чат: {ex}")