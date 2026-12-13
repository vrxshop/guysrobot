# handlers/autopost.py
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import json
import datetime
import logging
from db import supabase
from config import ADMIN_ID
from OP import REQUIRED_CHATS

router = Router()

# ================= СОСТОЯНИЯ =================
class AutopostCreate(StatesGroup):
    waiting_message = State()
    waiting_interval = State()
    waiting_buttons_count = State()
    waiting_btn_text = State()
    waiting_btn_url = State()
    choosing_chats = State()
    confirming = State()

class AutopostEdit(StatesGroup):
    waiting_new_text = State()

# ================= МЕНЮ АВТОПОСТИНГА =================

@router.callback_query(F.data == "admin_autopost")
async def admin_autopost_menu(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    
    # Получаем список конфигов
    res = supabase.table("autoposts").select("*").execute()
    configs = res.data if res.data else []
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="➕ Добавить конфиг", callback_data="autopost_add"))
    
    for conf in configs:
        status = "🟢" if conf["is_active"] else "🔴"
        # Берем кусочек текста для названия кнопки
        short_text = (conf["message_text"][:20] + "...") if conf["message_text"] and len(conf["message_text"]) > 20 else (conf["message_text"] or "Медиа")
        kb.row(InlineKeyboardButton(text=f"{status} {short_text}", callback_data=f"autopost_view:{conf['id']}"))
        
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="admin_panel")) # Возврат в главную панель
    
    await cb.message.edit_text(
        "📢 <b>Меню автопостинга</b>\nВыберите конфиг для настройки или добавьте новый:",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await cb.answer()

# ================= ПРОСМОТР КОНФИГА =================

@router.callback_query(F.data.startswith("autopost_view:"))
async def autopost_view(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    conf_id = int(cb.data.split(":")[1])
    
    res = supabase.table("autoposts").select("*").eq("id", conf_id).execute()
    if not res.data: return
    conf = res.data[0]
    
    status_text = "🟢 Работает" if conf["is_active"] else "🔴 Остановлен"
    buttons_text = ""
    for i, btn in enumerate(conf["buttons"]):
        buttons_text += f"\n{i+1}. {btn['text']} -> {btn['url']}"
    if not buttons_text: buttons_text = "Нет"
    
    text = (
        f"⚙️ <b>Настройки конфига #{conf_id}</b>\n\n"
        f"📊 Статус: {status_text}\n"
        f"⏱ Интервал: каждые {conf['interval_minutes']} мин.\n\n"
        f"📝 <b>Текст сообщения:</b>\n{conf['message_text'] or '[Медиа файл]'}\n\n"
        f"🔗 <b>Кнопки:</b>{buttons_text}"
    )
    
    kb = InlineKeyboardBuilder()
    if conf["is_active"]:
        kb.row(InlineKeyboardButton(text="🛑 Остановить", callback_data=f"autopost_stop:{conf_id}"))
    else:
        kb.row(InlineKeyboardButton(text="▶️ Запустить", callback_data=f"autopost_start:{conf_id}"))
        
    kb.row(InlineKeyboardButton(text="✏️ Настроить", callback_data=f"autopost_edit:{conf_id}"))
    kb.row(InlineKeyboardButton(text="🗑 Удалить", callback_data=f"autopost_del:{conf_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="admin_autopost"))
    
    await cb.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

# --- Запуск / Остановка / Удаление ---
@router.callback_query(F.data.startswith("autopost_start:"))
async def autopost_start(cb: CallbackQuery):
    conf_id = int(cb.data.split(":")[1])
    supabase.table("autoposts").update({"is_active": True}).eq("id", conf_id).execute()
    await cb.answer("✅ Автопостинг запущен!")
    await autopost_view(cb)

@router.callback_query(F.data.startswith("autopost_stop:"))
async def autopost_stop(cb: CallbackQuery):
    conf_id = int(cb.data.split(":")[1])
    supabase.table("autoposts").update({"is_active": False}).eq("id", conf_id).execute()
    await cb.answer("🛑 Автопостинг остановлен!")
    await autopost_view(cb)

@router.callback_query(F.data.startswith("autopost_del:"))
async def autopost_delete(cb: CallbackQuery):
    conf_id = int(cb.data.split(":")[1])
    supabase.table("autoposts").delete().eq("id", conf_id).execute()
    await cb.answer("🗑 Конфиг удален!", show_alert=True)
    await admin_autopost_menu(cb)

# ================= СОЗДАНИЕ КОНФИГА (FSM) =================

@router.callback_query(F.data == "autopost_add")
async def autopost_add_start(cb: CallbackQuery, state: FSMContext):
    await state.set_state(AutopostCreate.waiting_message)
    await cb.message.edit_text("📝 Отправьте сообщение (текст, фото или видео), которое нужно постить:")
    await cb.answer()

@router.message(AutopostCreate.waiting_message)
async def autopost_add_msg(message: Message, state: FSMContext):
    text = message.text or message.caption or ""
    file_id = None
    file_type = None
    
    if message.photo:
        file_id = message.photo[-1].file_id
        file_type = "photo"
    elif message.video:
        file_id = message.video.file_id
        file_type = "video"

    await state.update_data(text=text, file_id=file_id, file_type=file_type)
    await state.set_state(AutopostCreate.waiting_interval)
    await message.reply("⏱ Введите интервал в минутах (например, 60 для 1 часа):")

@router.message(AutopostCreate.waiting_interval)
async def autopost_add_interval(message: Message, state: FSMContext):
    try:
        interval = int(message.text.strip())
        if interval < 1: raise ValueError
    except ValueError:
        await message.reply("❌ Введите целое число больше 0.")
        return
    
    await state.update_data(interval=interval)
    await state.set_state(AutopostCreate.waiting_buttons_count)
    await message.reply("🔗 Сколько кнопок добавить под сообщением? (Введите 0, если без кнопок):")

@router.message(AutopostCreate.waiting_buttons_count)
async def autopost_add_btn_count(message: Message, state: FSMContext):
    try:
        count = int(message.text.strip())
        if count < 0 or count > 5: raise ValueError
    except ValueError:
        await message.reply("❌ Введите число от 0 до 5.")
        return
    
    await state.update_data(btn_count=count, buttons=[], current_btn=0)
    
    # ВМЕСТО ПРЕДПРОСМОТРА ВСЕГДА ВЫЗЫВАЕМ ВЫБОР ЧАТОВ
    await show_chats_selection(message, state, [])

@router.message(AutopostCreate.waiting_btn_text)
async def autopost_add_btn_text(message: Message, state: FSMContext):
    await state.update_data(current_btn_text=message.text.strip())
    await state.set_state(AutopostCreate.waiting_btn_url)
    await message.reply("Введите ссылку для этой кнопки (начиная с http):")

@router.message(AutopostCreate.waiting_btn_url)
async def autopost_add_btn_url(message: Message, state: FSMContext):
    url = message.text.strip()
    if not url.startswith("http"):
        await message.reply("❌ Ссылка должна начинаться с http или https.")
        return
        
    data = await state.get_data()
    buttons = data["buttons"]
    current_btn = data["current_btn"]
    btn_text = data["current_btn_text"]
    
    buttons.append({"text": btn_text, "url": url})
    current_btn += 1
    
    await state.update_data(buttons=buttons, current_btn=current_btn)
    
    if current_btn < data["btn_count"]:
        await state.set_state(AutopostCreate.waiting_btn_text)
        await message.reply(f"Введите название для {current_btn + 1}-й кнопки:")
    else:
        await show_chats_selection(message, state, [])

async def show_autopost_preview(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.set_state(AutopostCreate.confirming)
    
    # Формируем предпросмотр
    btn_text = ""
    for i, b in enumerate(data["buttons"]):
        btn_text += f"\n{i+1}. {b['text']} ({b['url']})"
    if not btn_text: btn_text = "Нет"
    
    # Получаем названия выбранных чатов
    from OP import REQUIRED_CHATS
    selected_titles = [c["title"] for c in REQUIRED_CHATS if c["id"] in data.get("selected_chats", [])]
    chats_text = ", ".join(selected_titles) if selected_titles else "Не выбраны"
    
    text = (
        f"👀 <b>Проверьте настройки конфига:</b>\n\n"
        f"📝 Текст: {data['text'] or '[Медиа]'}\n"
        f"⏱ Интервал: {data['interval']} мин.\n"
        f"📢 Чаты: {chats_text}\n"
        f"🔗 Кнопки: {btn_text}\n\n"
        "Все верно?"
    )
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✅ Все верно", callback_data="autopost_save"))
    kb.row(InlineKeyboardButton(text="❌ Отмена", callback_data="autopost_cancel"))
    
    # ВАЖНО: Используем answer_... (отправку нового сообщения), а не edit_...
    if data["file_type"] == "photo":
        await message.answer_photo(data["file_id"], caption=text, reply_markup=kb.as_markup(), parse_mode="HTML")
    elif data["file_type"] == "video":
        await message.answer_video(data["file_id"], caption=text, reply_markup=kb.as_markup(), parse_mode="HTML")
    else:
        await message.answer(text, reply_markup=kb.as_markup(), parse_mode="HTML")

@router.callback_query(F.data == "autopost_save", AutopostCreate.confirming)
async def autopost_save(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    
    try:
        # Используем безопасный метод .get()
        selected = data.get("selected_chats", [])
        
        if not selected:
            await cb.answer("❌ Вы не выбрали ни одного чата! Создайте конфиг заново.", show_alert=True)
            return
            
        insert_data = {
            "message_text": data.get("text", ""),
            "file_id": data.get("file_id"),
            "file_type": data.get("file_type"),
            "interval_minutes": data.get("interval", 1),
            "buttons": data.get("buttons", []),
            "target_chats": selected, 
            "is_active": True
        }
        
        # Пытаемся сохранить
        supabase.table("autoposts").insert(insert_data).execute()
        
        await cb.answer("✅ Автопостинг создан!", show_alert=True)
        
        # Возвращаемся в меню
        await admin_autopost_menu(cb)
        
    except Exception as e:
        import logging
        logging.error(f"❌ ОШИБКА ПРИ СОХРАНЕНИИ АВТОПОСТА: {e}")
        await cb.answer(f"❌ Ошибка: {e}", show_alert=True)

@router.callback_query(F.data == "autopost_cancel")
async def autopost_cancel(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.answer("❌ Отменено", show_alert=True)
    await admin_autopost_menu(cb)

# ================= РЕДАКТИРОВАНИЕ ТЕКСТА =================

@router.callback_query(F.data.startswith("autopost_edit:"))
async def autopost_edit_menu(cb: CallbackQuery):
    conf_id = int(cb.data.split(":")[1])
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="📝 Настроить текст", callback_data=f"autopost_edit_text:{conf_id}"))
    # Тут можно добавить другие кнопки настройки (интервал, кнопки) по аналогии
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"autopost_view:{conf_id}"))
    
    await cb.message.edit_text("⚙️ <b>Что хотите изменить?</b>", reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

@router.callback_query(F.data.startswith("autopost_edit_text:"))
async def autopost_edit_text_start(cb: CallbackQuery, state: FSMContext):
    conf_id = int(cb.data.split(":")[1])
    await state.update_data(edit_conf_id=conf_id)
    await state.set_state(AutopostEdit.waiting_new_text)
    
    await cb.message.edit_text("📝 Отправьте новый текст для этого автопоста:")
    await cb.answer()

@router.message(AutopostEdit.waiting_new_text)
async def autopost_edit_text_save(message: Message, state: FSMContext):
    data = await state.get_data()
    conf_id = data["edit_conf_id"]
    
    supabase.table("autoposts").update({"message_text": message.text}).eq("id", conf_id).execute()
    await state.clear()
    
    await message.reply("✅ Настройка сохранена!")
    # Эмулируем нажатие на просмотр конфига, чтобы вернуть меню
    cb = CallbackQuery(id="0", from_user=message.from_user, chat_instance="0", message=message, data=f"autopost_view:{conf_id}")
    await autopost_view(cb)
    
async def show_chats_selection(message_or_cb, state: FSMContext, selected_ids: list):
    await state.set_state(AutopostCreate.choosing_chats)
    await state.update_data(selected_chats=selected_ids)
    
    kb = InlineKeyboardBuilder()
    for chat in REQUIRED_CHATS:
        # Если чат уже выбран, ставим галочку
        is_selected = chat["id"] in selected_ids
        btn_text = f"✅ {chat['title']}" if is_selected else chat["title"]
        kb.row(InlineKeyboardButton(text=btn_text, callback_data=f"autopost_toggle_chat:{chat['id']}"))
        
    kb.row(InlineKeyboardButton(text="Готово ➡️", callback_data="autopost_chats_done"))
    
    text = "📢 <b>В какие чаты постить?</b>\nВыберите чаты из списка ниже и нажмите «Готово»:"
    
    if isinstance(message_or_cb, Message):
        await message_or_cb.reply(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    else:
        await message_or_cb.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")

@router.callback_query(F.data.startswith("autopost_toggle_chat:"))
async def autopost_toggle_chat(cb: CallbackQuery, state: FSMContext):
    chat_id = int(cb.data.split(":")[1])
    data = await state.get_data()
    selected = data.get("selected_chats", [])
    
    if chat_id in selected:
        selected.remove(chat_id)
    else:
        selected.append(chat_id)
        
    await show_chats_selection(cb, state, selected)
    await cb.answer()

@router.callback_query(F.data == "autopost_chats_done")
async def autopost_chats_done(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    selected = data.get("selected_chats", [])
    
    if not selected:
        await cb.answer("❌ Выберите хотя бы один чат!", show_alert=True)
        return
        
    # Теперь показываем предпросмотр (передаем cb.message, чтобы отредактировать сообщение)
    await show_autopost_preview(cb.message, state)
    await cb.answer()