# handlers/rep_list.py
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db import supabase
from formatters import fmt_rep_item

PAGE_SIZE = 6

def build_filter_kb(target_id: int, current: str) -> InlineKeyboardMarkup:
    def label(t, active):
        return f"• {t} •" if active == t else t
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=label("Положительные", current), callback_data=f"repsf:{target_id}:plus:1"),
        InlineKeyboardButton(text=label("Отрицательные", current), callback_data=f"repsf:{target_id}:minus:1"),
        InlineKeyboardButton(text=label("Все подряд", current), callback_data=f"repsf:{target_id}:all:1"),
    ]])

def build_page_kb(target_id: int, filter_type: str, page: int, total: int) -> InlineKeyboardMarkup | None:
    if total <= PAGE_SIZE:
        return None
    buttons = []
    if page > 1:
        buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"repsf:{target_id}:{filter_type}:{page-1}"))
    if page * PAGE_SIZE < total:
        buttons.append(InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"repsf:{target_id}:{filter_type}:{page+1}"))
    return InlineKeyboardMarkup(inline_keyboard=[buttons]) if buttons else None

def fetch_summary(target_id: int) -> dict:
    res = supabase.rpc("get_rep_summary", {"p_target_id": target_id}).execute()
    return res.data[0] if res.data else {"plus_count": 0, "plus_sum": 0, "minus_count": 0, "minus_sum": 0}

def fetch_page(target_id: int, filter_type: str, page: int):
    q = supabase.table("reps").select("*", count="exact").eq("target_id", target_id)
    if filter_type == "plus":
        q = q.eq("type", "plus")
    elif filter_type == "minus":
        q = q.eq("type", "minus")
    q = q.order("created_at", desc=True).range((page-1)*PAGE_SIZE, page*PAGE_SIZE - 1)
    res = q.execute()
    return res.data, res.count or 0

def build_list_text(target_id: int, filter_type: str, page: int, rows: list, total: int) -> str:
    s = fetch_summary(target_id)
    header = (
        f"⭐ Репутации пользователя {target_id}\n\n"
        f"➕ Положительных: {s['plus_count']}\n"
        f"➖ Отрицательных: {s['minus_count']}\n"
        f"📊 Всего: {s['plus_count'] + s['minus_count']}"
    )
    if not rows:
        return header + "\n\nПока пусто."

    start = (page-1)*PAGE_SIZE + 1
    end = start + len(rows) - 1
    label = {"plus": "📋 Положительные", "minus": "📋 Отрицательные", "all": "📋 Все подряд"}[filter_type]
    body = f"\n\n{label}\n📄 Страница: {start}-{end} из {total}\n\n"
    body += "\n\n".join(fmt_rep_item(r, i) for i, r in enumerate(rows, start))
    return header + body

async def send_rep_list(message: Message, target_id: int, page: int, filter_type: str):
    rows, total = fetch_page(target_id, filter_type, page)
    text = build_list_text(target_id, filter_type, page, rows, total)
    await message.answer(
        text,
        reply_markup=build_filter_kb(target_id, filter_type),
        disable_web_page_preview=True,
    )
    page_kb = build_page_kb(target_id, filter_type, page, total)
    if page_kb:
        await message.answer("⬇️ Навигация", reply_markup=page_kb)