# handlers/moderation.py
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton
import datetime
import logging
from db import supabase
from config import ADMIN_ID, GROUP_ID
from OP import REQUIRED_CHATS

router = Router()

# ================= ВСПОМОГАТЕЛЬНЫЕ =================

async def resolve_user(message: Message, text: str) -> tuple[int | None, str]:
    """Резолвит @username или ID. Возвращает (user_id, имя для отображения)"""
    target = text.strip()
    if target.startswith("@"):
        # Ищем в базе
        res = supabase.table("users").select("user_id, username").ilike("username", target.lstrip("@")).limit(1).execute()
        if res.data:
            return res.data[0]["user_id"], target
        return None, target
    else:
        try:
            uid = int(target)
            return uid, str(uid)
        except ValueError:
            return None, target

def parse_mute_command(text: str):
    """Парсит: /мут @user 10 причина"""
    parts = text.split(maxsplit=3)
    # parts: ['/мут', '@user', '10', 'причина...']
    if len(parts) < 4:
        return None, None, None
    target, duration_str, reason = parts[1], parts[2], parts[3]
    try:
        duration = int(duration_str)
        if duration <= 0: return None, None, None
    except ValueError:
        return None, None, None
    return target, duration, reason

def parse_ban_command(text: str):
    """Парсит: /бан @user причина only/all"""
    parts = text.split(maxsplit=2)
    # parts: ['/бан', '@user', 'причина...']
    if len(parts) < 3:
        return None, None, None
    target = parts[1]
    rest = parts[2]
    
    # Ищем last word: all или only
    words = rest.split()
    if not words:
        return None, None, None
        
    scope = words[-1].lower()
    if scope not in ["all", "only"]:
        return target, " ".join(words), None  # Причина есть, но тип не указан
        
    reason = " ".join(words[:-1]) if len(words) > 1 else "Без причины"
    return target, reason, scope

# ================= МУТ =================

@router.message(Command("мут"))
async def mute_user(message: Message):
    # Проверяем права (должен быть админ группы или ADMIN_ID)
    if message.from_user.id != ADMIN_ID:
        # Можно добавить проверку прав группы, но для простоты пускаем только тебя
        await message.reply("❌ У вас нет прав.")
        return
        
    target, duration, reason = parse_mute_command(message.text)
    if not target or not duration:
        await message.reply("❌ Формат: /мут @user 10 причина\nПример: /мут @user 30 оскорбления")
        return
        
    uid, display_name = await resolve_user(message, target)
    if not uid:
        await message.reply(f"❌ Пользователь {target} не найден в базе. Пусть напишет в чат.")
        return
        
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=duration)
    
    # Применяем мут в текущем чате (на всю группу)
    try:
        await message.bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=uid,
            permissions={"can_send_messages": False, "can_send_media_messages": False, "can_send_polls": False, "can_send_other_messages": False, "can_add_web_page_previews": False},
            until_date=expires
        )
    except Exception as e:
        await message.reply(f"❌ Не удалось замутить: {e}")
        return
        
    # Сохраняем в БД
    supabase.table("mutes").insert({
        "user_id": uid,
        "admin_id": message.from_user.id,
        "reason": reason,
        "duration_minutes": duration,
        "expires_at": expires.isoformat()
    }).execute()
    
    await message.answer(f"🔇 Пользователь {display_name} замучен на {duration} мин. Причина: {reason}")

# ================= БАН =================

@router.message(Command("бан"))
async def ban_user(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("❌ У вас нет прав.")
        return
        
    target, reason, scope = parse_ban_command(message.text)
    if not target or not reason:
        await message.reply("❌ Формат: /бан @user причина only/all\nГде all — забанить во всем проекте, only — только в группах.")
        return
        
    if not scope:
        await message.reply(
            "⚠️ Вы не указали тип бана. Добавьте в конец сообщения:\n"
            "• <b>all</b> — бан во всех каналах и группах проекта\n"
            "• <b>only</b> — бан только во всех группах проекта",
            parse_mode="HTML"
        )
        return
        
    uid, display_name = await resolve_user(message, target)
    if not uid:
        await message.reply(f"❌ Пользователь {target} не найден.")
        return
        
    banned_count = 0
    for chat in REQUIRED_CHATS:
        if scope == "only" and chat.get("type") != "group":
            continue # Только группы
            
        try:
            await message.bot.ban_chat_member(chat_id=chat["id"], user_id=uid)
            banned_count += 1
        except Exception as e:
            logging.error(f"Ошибка бана в {chat['id']}: {e}")
            
    # Сохраняем в БД
    supabase.table("bans").insert({
        "user_id": uid,
        "admin_id": message.from_user.id,
        "reason": reason,
        "scope": scope
    }).execute()
    
    await message.answer(f"🔨 Пользователь {display_name} забанен ({scope}). Причина: {reason}\nЗабанен в {banned_count} чатах.")

# ================= РАЗБАН =================

@router.message(Command("unban"))
async def unban_user(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("❌ У вас нет прав.")
        return
        
    parts = message.text.split(maxsplit=2)
    if len(parts) < 2:
        await message.reply("❌ Формат: /unban @user [only/all]")
        return
        
    target = parts[1]
    scope = "all" # По умолчанию разбанить везде
    if len(parts) > 2 and parts[2].lower() in ["only", "all"]:
        scope = parts[2].lower()
        
    uid, display_name = await resolve_user(message, target)
    if not uid:
        await message.reply("❌ Пользователь не найден.")
        return
        
    unbanned_count = 0
    for chat in REQUIRED_CHATS:
        if scope == "only" and chat.get("type") != "group":
            continue
            
        try:
            await message.bot.unban_chat_member(chat_id=chat["id"], user_id=uid)
            unbanned_count += 1
        except Exception as e:
            logging.error(f"Ошибка разбана в {chat['id']}: {e}")
            
    await message.answer(f"🕊 Пользователь {display_name} разбанен ({scope}). Разбанен в {unbanned_count} чатах.")

# ================= /info =================

@router.message(Command("info"))
async def user_info(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.reply("❌ У вас нет прав.")
        return
        
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("❌ Формат: /info @user или /info ID")
        return
        
    uid, display_name = await resolve_user(message, parts[1])
    if not uid:
        await message.reply("❌ Пользователь не найден.")
        return
        
    # Получаем историю мутов
    mutes_res = supabase.table("mutes").select("*").eq("user_id", uid).order("created_at", desc=True).execute()
    bans_res = supabase.table("bans").select("*").eq("user_id", uid).order("created_at", desc=True).execute()
    
    text = f"👤 <b>История наказаний для {display_name}</b> (ID: {uid})\n\n"
    
    text += "🔇 <b>Муты:</b>\n"
    if mutes_res.data:
        for m in mutes_res.data[:5]: # последние 5
            text += f"• {m['created_at'][:16]} — {m['duration_minutes']} мин. ({m['reason']})\n"
        if len(mutes_res.data) > 5:
            text += f"... и еще {len(mutes_res.data) - 5}\n"
    else:
        text += "Нет\n"
        
    text += "\n🔨 <b>Баны:</b>\n"
    if bans_res.data:
        for b in bans_res.data[:5]:
            text += f"• {b['created_at'][:16]} — ({b['scope']}) {b['reason']}\n"
        if len(bans_res.data) > 5:
            text += f"... и еще {len(bans_res.data) - 5}\n"
    else:
        text += "Нет\n"
        
    await message.reply(text, parse_mode="HTML")