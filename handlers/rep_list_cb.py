# handlers/rep_list_cb.py
from aiogram import Router, F
from aiogram.types import CallbackQuery
from handlers.rep_list import fetch_page, build_list_text, build_filter_kb, build_page_kb

router = Router()

@router.callback_query(F.data.startswith("repsf:"))
async def on_filter(cb: CallbackQuery):
    _, target_id, filter_type, page = cb.data.split(":")
    target_id, page = int(target_id), int(page)
    rows, total = fetch_page(target_id, filter_type, page)
    text = build_list_text(target_id, filter_type, page, rows, total)
    await cb.message.edit_text(
        text,
        reply_markup=build_filter_kb(target_id, filter_type),
        disable_web_page_preview=True,
    )
    page_kb = build_page_kb(target_id, filter_type, page, total)
    if page_kb:
        # Правим соседнее сообщение с навигацией, если оно есть
        try:
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.message.chat.id,
                message_id=cb.message.message_id + 1,
                reply_markup=page_kb,
            )
        except Exception:
            pass
    await cb.answer()