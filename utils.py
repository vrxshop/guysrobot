# utils.py
import re
import logging
from aiogram.types import Message
from db import supabase
from OP import REQUIRED_CHATS

REP_PATTERN = re.compile(
    r'^([+-])реп\s+(@\w+|\d+)\s+(.+?)\s+(\d+(?:\.\d+)?)\s*\$?\s*$',
    re.IGNORECASE
)

def get_message_link(message: Message) -> str:
    chat_id = str(message.chat.id)
    internal_id = chat_id[4:] if chat_id.startswith("-100") else chat_id.lstrip("-")
    return f"https://t.me/c/{internal_id}/{message.message_id}"

async def resolve_username(username: str) -> int | None:
    """Ищем user_id по @username в нашей таблице users."""
    uname = username.lstrip("@").lower()
    res = supabase.table("users").select("user_id").ilike("username", uname).limit(1).execute()
    if res.data:
        return res.data[0]["user_id"]
    return None

def upsert_user(user_id: int, username: str | None, first_name: str | None):
    """Сохраняем/обновляем пользователя при любом сообщении."""
    supabase.table("users").upsert({
        "user_id": user_id,
        "username": username,
        "first_name": first_name,
    }, on_conflict="user_id").execute()
    
def get_user_row(user_id: int) -> dict | None:
    res = supabase.table("users").select("*").eq("user_id", user_id).limit(1).execute()
    return res.data[0] if res.data else None

def get_last_rep(user_id: int) -> dict | None:
    res = (supabase.table("reps")
           .select("created_at, type")
           .eq("target_id", user_id)
           .order("created_at", desc=True)
           .limit(1).execute())
    return res.data[0] if res.data else None
    
async def check_all_subscriptions(bot, user_id: int) -> bool:
    """Возвращает True, если юзер подписан на ВСЕ каналы/группы из OP.py"""
    for chat in REQUIRED_CHATS:
        try:
            member = await bot.get_chat_member(chat_id=chat["id"], user_id=user_id)
            if member.status not in ["member", "administrator", "creator"]:
                return False  # Нашли канал, где он не подписан
        except Exception as e:
            logging.error(f"Ошибка проверки подписки на {chat['id']}: {e}")
            return False # Если бот не может проверить (например, его нет в канале), считаем что не подписан
    return True