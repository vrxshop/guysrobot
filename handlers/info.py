# handlers/info.py
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from db import supabase
from utils import resolve_username, upsert_user, get_user_row, get_last_rep
from handlers.rep_list import fetch_summary
from formatters import fmt_date_short

router = Router()

# handlers/info.py
@router.message(Command("и"))
async def show_info(message: Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("❌ Формат: `/и @user` или `/и 123456789`")
        return

    target_raw = parts[1].strip()
    if target_raw.startswith("@"):
        target_id = await resolve_username(target_raw)
    else:
        try:
            target_id = int(target_raw)
        except ValueError:
            await message.reply("❌ Некорректный ID.")
            return

    if not target_id:
        await message.reply("❌ Пользователь не найден в базе.")
        return

    # Счётчик "Интересовались"
    supabase.rpc("increment_views", {"p_user_id": target_id}).execute()

    user = get_user_row(target_id) or {}
    s = fetch_summary(target_id)
    plus_count = s["plus_count"] or 0
    plus_sum = float(s["plus_sum"] or 0)
    minus_count = s["minus_count"] or 0
    minus_sum = float(s["minus_sum"] or 0)
    total = plus_count + minus_count

    # процент хороших
    percent = round(plus_count / total * 100) if total else 0
    emoji = "👍" if percent >= 50 else "👎"

    last = get_last_rep(target_id)
    if last:
        last_line = f"Последняя репутация: {fmt_date_short(last['created_at'])} · {emoji} · {percent}%"
    else:
        last_line = "Последняя репутация: —"

    username = f"@{user['username']}" if user.get("username") else f"ID {target_id}"
    reg = fmt_date_short(user["registered_at"]) if user.get("registered_at") else "—"

    text = (
        f"ℹ️ Информация о пользователе\n\n"
        f"🆔 ID: {target_id}\n"
        f"👤 Имя пользователя: {username}\n"
        f"😀 Подписка: не куплена\n\n"
        f"⭐️ Репутация:\n"
        f"➕ {plus_count} ({plus_sum:.2f}$)  ➖ {minus_count} ({minus_sum:.2f}$)\n"
        f"{last_line}\n\n"
        f"✅ Сделки: {user.get('deals_count', 0)} ({float(user.get('deals_sum', 0)):.2f}$)\n"
        f"🏆 Арбитражи: +{user.get('arbitrages_plus', 0)} / -{user.get('arbitrages_minus', 0)}\n"
        f"💲 Депозит: {float(user.get('deposit', 0)):.2f}$\n\n"
        f"📅 Регистрация: {reg}\n"
        f"👀 Интересовались: {user.get('views_count', 0)} раз"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="Все репутации",
            url=f"https://t.me/guysrobot?start=reps{target_id}"
        )
    ]])

    await message.reply(text, reply_markup=kb)