# handlers/broadcast.py
import asyncio
import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from config import ADMIN_ID
from db import supabase

router = Router()

class Broadcast(StatesGroup):
    waiting_message = State()

@router.message(Command("broadcast"))
async def broadcast_start(message: Message, state: FSMContext):
    # Проверка админа — и в личке, и в группе
    if message.from_user.id != ADMIN_ID:
        await message.reply("❌ Нет доступа.")
        return

    await state.set_state(Broadcast.waiting_message)
    await message.reply(
        "📨 Отправь сообщение для рассылки.\n"
        "Можно с фото/видео/документом. Отмена: /cancel"
    )

@router.message(Command("cancel"))
async def broadcast_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.reply("Отменено.")

@router.message(Broadcast.waiting_message)
async def broadcast_send(message: Message, state: FSMContext, bot):
    await state.clear()

    # Тянем всех юзеров из БД
    res = supabase.table("users").select("user_id").execute()
    user_ids = [row["user_id"] for row in res.data]

    if not user_ids:
        await message.reply("❌ В базе нет пользователей.")
        return

    status = await message.reply(f"⏳ Рассылаю {len(user_ids)} пользователям...")

    ok, fail = 0, 0
    for uid in user_ids:
        try:
            # Копируем сообщение как есть (текст + медиа)
            await message.copy_to(chat_id=uid)
            ok += 1
        except Exception as e:
            logging.warning(f"broadcast fail {uid}: {e}")
            fail += 1
        # Telegram лимит: ~30 сообщений/сек. 20/сек — безопасно.
        await asyncio.sleep(0.05)

    await status.edit_text(
        f"✅ Рассылка завершена.\n"
        f"Доставлено: {ok}\n"
        f"Ошибок: {fail}"
    )