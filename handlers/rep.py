# handlers/rep.py
from aiogram import Router, F
from aiogram.types import Message
from db import supabase
from utils import REP_PATTERN, get_message_link, resolve_username, upsert_user

router = Router()

# Разрешаем срабатывание и на текст, и на caption с фото
@router.message(F.text.regexp(r'^[+-]реп\s') | F.caption.regexp(r'^[+-]реп\s'))
async def handle_rep(message: Message):
    # Проверка наличия фото
    if not message.photo:
        await message.reply("❌ Нет скриншота-пруфа...")
        return

    # ВАЖНО: текст нужно брать из text или caption
    raw_text = message.text or message.caption or ""
    
    match = REP_PATTERN.match(raw_text.strip())
    if not match:
        await message.reply("❌ Неверный формат...")
        return

    sign, target_raw, reason, amount = match.groups()
    rep_type = "plus" if sign == "+" else "minus"

    # 3. Определяем target_id
    if target_raw.startswith("@"):
        target_id = await resolve_username(target_raw)
    else:
        target_id = int(target_raw)

    if not target_id:
        await message.reply(
            "❌ Не могу найти пользователя по юзернейму.\n"
            "Пусть он напишет что-нибудь в чат, или укажи его ID."
        )
        return

    if target_id == message.from_user.id:
        await message.reply("❌ Нельзя ставить репутацию самому себе.")
        return

    # 4. Сохраняем автора (чтобы потом был username)
    upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)

    # 5. Пишем репутацию
    supabase.table("reps").insert({
        "target_id": target_id,
        "from_id": message.from_user.id,
        "from_username": message.from_user.username,
        "type": rep_type,
        "amount": float(amount),
        "comment": reason.strip(),
        "proof_link": get_message_link(message),
    }).execute()

    await message.reply("✅ Репутация сохранена.")