import uuid
import asyncio
import math
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from db import supabase
from config import ADMIN_ID

router = Router()

# ================= СОСТОЯНИЯ =================
class DealCreate(StatesGroup):
    choosing_role = State()
    entering_amount = State()
    choosing_commission = State()
    entering_terms = State()
    confirming = State()

class DealMessage(StatesGroup):
    waiting_msg = State()

class ArbiterMessage(StatesGroup):
    waiting_msg = State()

class ArbiterReply(StatesGroup):
    waiting_message = State()

# ================= СОЗДАНИЕ СДЕЛКИ =================

# 1. ШАГ 1: Выбор роли
@router.callback_query(F.data == "menu_create_deal")
async def deal_step1(cb: CallbackQuery, state: FSMContext):
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="🛒 Покупатель", callback_data="deal_role:buyer"))
    kb.row(InlineKeyboardButton(text="📦 Продавец", callback_data="deal_role:seller"))
    kb.row(InlineKeyboardButton(text="⚠️ Отмена", callback_data="menu_back"))
    
    await cb.message.edit_text(
        "💎 <b>СОЗДАНИЕ СДЕЛКИ · ШАГ 1/6</b>\n\n"
        "Выберите свою роль в сделке.\n\n"
        "🛒 Покупатель — оплачивает товар или услугу.\n"
        "📦 Продавец — передаёт товар или услугу.\n\n"
        "⬇️ Выберите роль кнопкой ниже.",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await state.set_state(DealCreate.choosing_role)
    await cb.answer()

# 2. ШАГ 2: Ввод суммы
@router.callback_query(F.data.startswith("deal_role:"))
async def deal_step2(cb: CallbackQuery, state: FSMContext):
    role = cb.data.split(":")[1]
    await state.update_data(role=role)
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_create_deal"))
    kb.row(InlineKeyboardButton(text="⚠️ Отмена", callback_data="menu_back"))
    
    await cb.message.edit_text(
        "💳 <b>СОЗДАНИЕ СДЕЛКИ · ШАГ 2/6</b>\n\n"
        "Введите сумму сделки в <b>USDT</b>.\n\n"
        "Комиссия будет рассчитана автоматически на следующем шаге.\n\n"
        "<blockquote>Пример: 100 или 25.50</blockquote>\n\n"
        "✍️ Введите сумму сделки:",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await state.set_state(DealCreate.entering_amount)
    await cb.answer()

# 3. ШАГ 3: Выбор комиссии (ждем текст)
@router.message(DealCreate.entering_amount)
async def deal_step3(message: Message, state: FSMContext):
    try:
        amount = float(message.text.strip().replace(",", "."))
        if amount < 1:
            await message.reply("❌ Минимальная сумма сделки — 1 USDT.")
            return
    except ValueError:
        await message.reply("❌ Пожалуйста, введите корректное число (например, 100 или 25.50).")
        return
    
    await state.update_data(amount=amount)
    
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="🚀 0%", callback_data="deal_comm:0"),
        InlineKeyboardButton(text="🚀 25%", callback_data="deal_comm:25"),
        InlineKeyboardButton(text="🚀 50%", callback_data="deal_comm:50")
    )
    kb.row(
        InlineKeyboardButton(text="🚀 75%", callback_data="deal_comm:75"),
        InlineKeyboardButton(text="🚀 100%", callback_data="deal_comm:100")
    )
    data = await state.get_data()
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"deal_role:{data.get('role', 'buyer')}"))
    kb.row(InlineKeyboardButton(text="⚠️ Отмена", callback_data="menu_back"))
    
    await message.answer(
        "⚖️ <b>СОЗДАНИЕ СДЕЛКИ · ШАГ 3/6</b>\n\n"
        "<b>Комиссия сервиса</b>\n\n"
        f"Сумма сделки: {amount:.2f} USDT\n"
        "Комиссия: 2%\n"
        "Выберите долю комиссии, которую оплачиваете вы.\n\n"
        "• 0% — комиссию оплачивает партнёр\n"
        "• 50% — комиссия делится поровну\n"
        "• 100% — комиссию оплачиваете вы",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await state.set_state(DealCreate.choosing_commission)

# 4. ШАГ 4: Ввод условий (ждем колбек комиссии)
@router.callback_query(F.data.startswith("deal_comm:"), DealCreate.choosing_commission)
async def deal_step4(cb: CallbackQuery, state: FSMContext):
    comm = int(cb.data.split(":")[1])
    await state.update_data(commission=comm)
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_create_deal"))
    kb.row(InlineKeyboardButton(text="⚠️ Отмена", callback_data="menu_back"))
    
    await cb.message.edit_text(
        "📝 <b>СОЗДАНИЕ СДЕЛКИ · ШАГ 4/6</b>\n\n"
        "Опишите условия сделки — их увидят обе стороны. В случае спора арбитраж учитывает только указанные условия.\n\n"
        "<b>Заполните шаблон одним сообщением:</b>\n"
        "1) Обязанности продавца:\n"
        "2) Обязанности покупателя:\n"
        "3) Предмет сделки:\n"
        "4) Сроки выполнения и проверки:\n"
        "5) Условия завершения сделки:\n"
        "6) Что считается нарушением:\n\n"
        "✍️ Введите условия сделки:",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await state.set_state(DealCreate.entering_terms)
    await cb.answer()

# 5. ШАГ 5: Проверка данных (ждем текст условий)
@router.message(DealCreate.entering_terms)
async def deal_step5(message: Message, state: FSMContext):
    terms = message.text.strip()
    if len(terms) < 10:
        await message.reply("❌ Условия слишком короткие. Опишите сделку подробнее.")
        return
    await state.update_data(terms=terms)
    
    data = await state.get_data()
    role_text = "Покупатель" if data["role"] == "buyer" else "Продавец"
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✅ Подтвердить и отправить", callback_data="deal_confirm"))
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_create_deal"))
    kb.row(InlineKeyboardButton(text="⚠️ Отмена", callback_data="menu_back"))
    
    await message.answer(
        "📦 <b>СОЗДАНИЕ СДЕЛКИ · ШАГ 5/6</b>\n\n"
        "Проверьте данные: после подтверждения изменить условия будет нельзя.\n\n"
        "📄 <b>ДЕТАЛИ СДЕЛКИ</b>\n\n"
        f"👤 Ваша роль: {role_text}\n"
        f"💵 Сумма к оплате: {data['amount']:.2f} USDT\n"
        f"⚖️ Комиссия: вы {data['commission']}% / партнёр {100 - data['commission']}%\n"
        f"📝 Условия:\n{terms}\n\n"
        "<blockquote>Нажимая «✅ Подтвердить и отправить», вы подтверждаете корректность данных и согласие с правилами сервиса.</blockquote>\n\n"
        "✅ Всё верно?",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await state.set_state(DealCreate.confirming)

# 6. ШАГ 6: Создание в БД и таймер автоотмены
@router.callback_query(F.data == "deal_confirm", DealCreate.confirming)
async def deal_step6(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    
    deal_code = str(uuid.uuid4()).replace("-", "")
    role_text = "Покупатель" if data["role"] == "buyer" else "Продавец"
    partner_role = "Продавца" if data["role"] == "buyer" else "Покупателя"
    
    supabase.table("deals").insert({
        "deal_code": deal_code,
        "creator_id": cb.from_user.id,
        "creator_role": data["role"],
        "amount": data["amount"],
        "commission_percent": data["commission"],
        "terms": data["terms"],
        "status": "waiting_partner"
    }).execute()
    
    invite_link = f"https://t.me/guysrobot?start=deal_{deal_code}"
    
    text = (
        "✅ <b>СДЕЛКА СОЗДАНА · ШАГ 6/6</b>\n\n"
        "🔗 <b>ССЫЛКА ДЛЯ ВХОДА</b>\n"
        f"<code>{invite_link}</code>\n\n"
        "<blockquote>Перешлите это сообщение партнеру. Он должен перейти в сделку из пересланного сообщения.</blockquote>\n\n"
        f"👤 Ожидаем: {partner_role}\n"
        "⏳ Время на принятие: 15 минут\n\n"
        "Если партнёр не присоединится вовремя, сделка будет отменена автоматически."
    )
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="🔗 Поделиться сделкой", url=f"https://t.me/share/url?url={invite_link}&text=Приглашение%20в%20сделку"))
    kb.row(InlineKeyboardButton(text="⬅️ В меню", callback_data="menu_back"))
    
    await cb.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()
    
    # Запускаем таймер автоотмены
    asyncio.create_task(cancel_deal_timer(deal_code, cb.bot))

# ================= ПРИНЯТИЕ И ОПЛАТА =================

@router.callback_query(F.data.startswith("deal_accept:"))
async def deal_accept(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    
    # Записываем партнера
    supabase.table("deals").update({
        "partner_id": cb.from_user.id,
        "status": "waiting_payment"
    }).eq("deal_code", deal_code).execute()
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    try:
        await cb.bot.send_message(
            seller_id,
            "⏳ <b>ОЖИДАЙТЕ ОПЛАТУ</b>\n\n"
            "Покупатель оплачивает сделку. После поступления средств вы получите уведомление.\n\n"
            f"Код сделки: <code>{deal_code}</code>",
            parse_mode="HTML"
        )
    except Exception:
        pass
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="💳 Оплатить с баланса", callback_data=f"deal_pay:{deal_code}"))
    kb.row(InlineKeyboardButton(text="⬅️ В меню", callback_data="menu_back"))
    
    await cb.bot.send_message(
        buyer_id,
        "💳 <b>ОЖИДАЕМ ОПЛАТУ</b>\n\n"
        "Внесите оплату по сделке в течение 15 минут.\n\n"
        f"Код сделки: <code>{deal_code}</code>",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )
    
    await cb.message.edit_text("✅ Вы приняли сделку! Сделка начнется, после оплаты покупателем")
    await cb.answer()

@router.callback_query(F.data.startswith("deal_pay:"))
async def deal_pay(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    user_id = cb.from_user.id
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    if user_id != buyer_id:
        await cb.answer("❌ Оплатить сделку может только Покупатель.", show_alert=True)
        return
        
    from utils import get_user_row
    user = get_user_row(user_id) or {}
    balance = float(user.get("balance", 0))
    
    comm_money = deal["amount"] * 0.02
    buyer_comm_percent = deal["commission_percent"] if deal["creator_role"] == "buyer" else (100 - deal["commission_percent"])
    buyer_pays = deal["amount"] + (comm_money * (buyer_comm_percent / 100))
    
    if balance < buyer_pays:
        await cb.answer(f"❌ Недостаточно средств. Нужно {buyer_pays:.2f} USDT (с учетом комиссии).", show_alert=True)
        return
        
    supabase.table("users").update({"balance": balance - buyer_pays}).eq("user_id", user_id).execute()
    supabase.table("deals").update({"status": "in_progress"}).eq("deal_code", deal_code).execute()
    
    # Клавиатура для Покупателя (как на 1 скрине)
    kb_buyer = InlineKeyboardBuilder()
    kb_buyer.row(InlineKeyboardButton(text="🆘 Арбитраж / спор", callback_data=f"deal_dispute:{deal_code}"))
    kb_buyer.row(InlineKeyboardButton(text="❌ Отменить сделку", callback_data=f"deal_cancel_req:{deal_code}"))
    kb_buyer.row(InlineKeyboardButton(text="💬 Отправить сообщение", callback_data=f"deal_msg:{deal_code}"))

    # Клавиатура для Продавца (как на 2 скрине)
    kb_seller = InlineKeyboardBuilder()
    kb_seller.row(InlineKeyboardButton(text="✅ Я выполнил условия", callback_data=f"deal_completed:{deal_code}"))
    kb_seller.row(InlineKeyboardButton(text="🆘 Арбитраж / спор", callback_data=f"deal_dispute:{deal_code}"))
    kb_seller.row(InlineKeyboardButton(text="❌ Отменить сделку", callback_data=f"deal_cancel_req:{deal_code}"))
    kb_seller.row(InlineKeyboardButton(text="💬 Отправить сообщение", callback_data=f"deal_msg:{deal_code}"))
    
    text = (
        "🚀 <b>СДЕЛКА НАЧАЛАСЬ</b>\n\n"
        f"Сделка <code>{deal_code}</code> оплачена.\n"
        "Продавец выполняет условия, покупатель ожидает результата.\n\n"
        "<blockquote>Если возникнут разногласия, откройте спор.</blockquote>"
    )
    
    # Отправляем покупателю и продавцу их меню
    await cb.bot.send_message(buyer_id, text, reply_markup=kb_buyer.as_markup(), parse_mode="HTML")
    await cb.bot.send_message(seller_id, text, reply_markup=kb_seller.as_markup(), parse_mode="HTML")
    
    await cb.message.edit_text("✅ Сделка успешно оплачена!")
    await cb.answer()

# ================= ОТМЕНА СДЕЛКИ =================

@router.callback_query(F.data.startswith("deal_cancel_req:"))
async def deal_cancel_request(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    user_id = cb.from_user.id
    
    supabase.table("deals").update({"cancel_offer_by": user_id}).eq("deal_code", deal_code).execute()
    
    res = supabase.table("deals").select("creator_id, partner_id").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    other_id = deal["creator_id"] if user_id == deal["partner_id"] else deal["partner_id"]
    
    await cb.message.edit_text("⏳ <b>Предложение отправлено</b>\nОжидайте ответа второй стороны.", parse_mode="HTML")
    
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✅ Принять предложение", callback_data=f"deal_cancel_acc:{deal_code}"))
    kb.row(InlineKeyboardButton(text="❌ Отклонить предложение", callback_data=f"deal_cancel_dec:{deal_code}"))
    
    await cb.bot.send_message(
        other_id,
        "⚠️ <b>Другая сторона предлагает отменить сделку.</b>\n"
        "Средства вернутся на баланс покупателя.",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await cb.answer()

@router.callback_query(F.data.startswith("deal_cancel_acc:"))
async def deal_cancel_accept(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    
    comm_money = deal["amount"] * 0.03
    buyer_comm_percent = deal["commission_percent"] if deal["creator_role"] == "buyer" else (100 - deal["commission_percent"])
    buyer_pays = deal["amount"] + (comm_money * (buyer_comm_percent / 100))
    
    supabase.rpc("add_balance", {"p_user_id": buyer_id, "p_amount": buyer_pays}).execute()
    supabase.table("deals").update({"status": "cancelled"}).eq("deal_code", deal_code).execute()
    
    await cb.bot.send_message(deal["creator_id"], "❌ <b>Сделка отменена по согласию сторон.</b>\nСредства возвращены покупателю.", parse_mode="HTML")
    await cb.bot.send_message(deal["partner_id"], "❌ <b>Сделка отменена по согласию сторон.</b>", parse_mode="HTML")
    await cb.message.edit_text("✅ Вы приняли отмену.")
    await cb.answer()

@router.callback_query(F.data.startswith("deal_cancel_dec:"))
async def deal_cancel_decline(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    # Сбрасываем предложение
    supabase.table("deals").update({"cancel_offer_by": None}).eq("deal_code", deal_code).execute()
    
    # Уведомляем того, кто отклонил (в текущем чате)
    await cb.message.edit_text("❌ <b>Предложение отклонено. Сделка продолжается.</b>", parse_mode="HTML")
    
    # Определяем, кто второй участник
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    other_id = buyer_id if cb.from_user.id == seller_id else seller_id
    
    # Отправляем уведомление ВТОРОЙ стороне
    try:
        await cb.bot.send_message(
            other_id,
            "❌ <b>Предложение отклонено. Сделка продолжается.</b>",
            parse_mode="HTML"
        )
    except Exception:
        pass  # если юзер заблокировал бота
    
    # Возвращаем меню обоим (как в прошлом коде, чтобы не терять кнопки)
    kb_buyer = InlineKeyboardBuilder()
    kb_buyer.row(InlineKeyboardButton(text="🆘 Арбитраж / спор", callback_data=f"deal_dispute:{deal_code}"))
    kb_buyer.row(InlineKeyboardButton(text="❌ Отменить сделку", callback_data=f"deal_cancel_req:{deal_code}"))
    kb_buyer.row(InlineKeyboardButton(text="💬 Отправить сообщение", callback_data=f"deal_msg:{deal_code}"))

    kb_seller = InlineKeyboardBuilder()
    kb_seller.row(InlineKeyboardButton(text="✅ Я выполнил условия", callback_data=f"deal_completed:{deal_code}"))
    kb_seller.row(InlineKeyboardButton(text="🆘 Арбитраж / спор", callback_data=f"deal_dispute:{deal_code}"))
    kb_seller.row(InlineKeyboardButton(text="❌ Отменить сделку", callback_data=f"deal_cancel_req:{deal_code}"))
    kb_seller.row(InlineKeyboardButton(text="💬 Отправить сообщение", callback_data=f"deal_msg:{deal_code}"))
    
    menu_text = (
        "🚀 <b>СДЕЛКА НАЧАЛАСЬ</b>\n\n"
        f"Сделка <code>{deal_code}</code> оплачена.\n"
        "Продавец выполняет условия, покупатель ожидает результата.\n\n"
        "<blockquote>Если возникнут разногласия, откройте спор.</blockquote>"
    )
    
    await cb.bot.send_message(buyer_id, menu_text, reply_markup=kb_buyer.as_markup(), parse_mode="HTML")
    await cb.bot.send_message(seller_id, menu_text, reply_markup=kb_seller.as_markup(), parse_mode="HTML")
    
    await cb.answer()

# ================= СООБЩЕНИЯ СТОРОН =================

@router.callback_query(F.data.startswith("deal_msg:"))
async def deal_msg_start(cb: CallbackQuery, state: FSMContext):
    deal_code = cb.data.split(":")[1]
    await state.update_data(deal_code=deal_code)
    await state.set_state(DealMessage.waiting_msg)
    await cb.message.answer("💬 Напишите сообщение (текст или фото):")
    await cb.answer()

@router.message(DealMessage.waiting_msg)
async def deal_msg_process(message: Message, state: FSMContext):
    data = await state.get_data()
    deal_code = data["deal_code"]
    
    res = supabase.table("deals").select("creator_id, partner_id").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    other_id = deal["creator_id"] if message.from_user.id == deal["partner_id"] else deal["partner_id"]
    
    msg_text = message.text or message.caption or ""
    file_id = None
    file_type = None
    if message.photo:
        file_id = message.photo[-1].file_id
        file_type = "photo"
    elif message.document:
        file_id = message.document.file_id
        file_type = "document"
        
    supabase.table("deal_messages").insert({
        "deal_code": deal_code,
        "sender_id": message.from_user.id,
        "message_text": msg_text,
        "file_id": file_id,
        "file_type": file_type
    }).execute()
    
    if file_type == "photo":
        await message.bot.send_photo(other_id, file_id, caption=f"💬 Сообщение по сделке:\n{msg_text}")
    elif file_type == "document":
        await message.bot.send_document(other_id, file_id, caption=f"💬 Сообщение по сделке:\n{msg_text}")
    else:
        await message.bot.send_message(other_id, f"💬 Сообщение по сделке:\n{msg_text}")
        
    await message.reply("✅ Сообщение отправлено.")
    await state.clear()

# ================= АРБИТРАЖ И СПОР =================

@router.callback_query(F.data.startswith("deal_dispute:"))
async def deal_dispute(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    
    # Обновляем статус в БД
    supabase.table("deals").update({"dispute_status": "open", "status": "dispute"}).eq("deal_code", deal_code).execute()
    
    res = supabase.table("deals").select("creator_id, partner_id").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    # Кнопка для связи с арбитром
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="💬 Написать сообщение", callback_data=f"deal_arb_msg:{deal_code}"))
    
    text = (
        "⚖️ <b>АРБИТРАЖ ОТКРЫТ</b>\n\n"
        "Инициатор: Покупатель\n\n"
        "Модератор или арбитр приглашён в сделку."
    )
    
    # Отправляем обеим сторонам
    await cb.bot.send_message(deal["creator_id"], text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.bot.send_message(deal["partner_id"], text, reply_markup=kb.as_markup(), parse_mode="HTML")
    
    # Уведомляем тебя (Арбитра)
    await cb.bot.send_message(
        ADMIN_ID, 
        f"🚨 <b>НОВЫЙ АРБИТРАЖ!</b>\nСделка: <code>{deal_code}</code>\n\nНажми /arbitrages, чтобы открыть панель.",
        parse_mode="HTML"
    )
    
    await cb.message.edit_text("✅ Арбитраж открыт. Арбитр уведомлен.")
    await cb.answer()

@router.callback_query(F.data.startswith("deal_arb_msg:"))
async def deal_arb_msg_start(cb: CallbackQuery, state: FSMContext):
    deal_code = cb.data.split(":")[1]
    await state.update_data(deal_code=deal_code)
    await state.set_state(ArbiterMessage.waiting_msg)
    await cb.message.answer("💬 Напишите сообщение для арбитра (текст или фото):")
    await cb.answer()

@router.message(ArbiterMessage.waiting_msg)
async def deal_arb_msg_process(message: Message, state: FSMContext):
    data = await state.get_data()
    deal_code = data["deal_code"]
    
    msg_text = message.text or message.caption or ""
    file_id = None
    file_type = None
    if message.photo:
        file_id = message.photo[-1].file_id
        file_type = "photo"
    elif message.document:
        file_id = message.document.file_id
        file_type = "document"
        
    supabase.table("arbiter_messages").insert({
        "deal_code": deal_code,
        "sender_id": message.from_user.id,
        "message_text": msg_text,
        "file_id": file_id,
        "file_type": file_type
    }).execute()
    
    # Уведомление админу (без пересылки всего текста, чтобы не спамить)
    await message.bot.send_message(
        ADMIN_ID, 
        f"📩 <b>Новое сообщение в арбитраже!</b>\n"
        f"Сделка: <code>{deal_code}</code>\n"
        f"От: <code>{message.from_user.id}</code>\n\n"
        f"Откройте /arbitrages, чтобы посмотреть все детали.",
        parse_mode="HTML"
    )
        
    await message.reply("✅ Сообщение отправлено арбитру.")
    await state.clear()

# ================= ПАНЕЛЬ АРБИТРА =================

@router.message(Command("arbitrages"))
async def arbiter_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
        
    res = supabase.table("deals").select("deal_code, amount").eq("dispute_status", "open").execute()
    if not res.data:
        await message.answer("Нет активных арбитражей.")
        return
        
    kb = InlineKeyboardBuilder()
    for deal in res.data:
        kb.row(InlineKeyboardButton(
            text=f"Сделка {deal['deal_code'][:8]}... ({deal['amount']} USDT)",
            callback_data=f"arb_view:{deal['deal_code']}"
        ))
        
    await message.answer("⚖️ <b>Активные арбитражи:</b>\nВыберите сделку для просмотра:", reply_markup=kb.as_markup(), parse_mode="HTML")

@router.callback_query(F.data.startswith("arb_view:"))
async def arbiter_view(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    deal_code = cb.data.split(":")[1]
    
    d_res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = d_res.data[0]
    
    await cb.message.answer(
        f"📁 <b>ДЕЛО ПО СДЕЛКЕ</b> <code>{deal_code}</code>\n"
        f"Сумма: {deal['amount']} USDT\n"
        f"Условия: {deal['terms']}\n"
        f"Создатель: <code>{deal['creator_id']}</code>\n"
        f"Партнер: <code>{deal['partner_id']}</code>\n\n"
        f"<b>--- ПЕРЕПИСКА СТОРОН ---</b>",
        parse_mode="HTML"
    )
    
    msgs = supabase.table("deal_messages").select("*").eq("deal_code", deal_code).order("created_at").execute()
    for m in msgs.data:
        prefix = f"[{m['sender_id']}]: "
        if m["file_type"] == "photo":
            await cb.message.answer_photo(m["file_id"], caption=f"{prefix}{m['message_text']}")
        elif m["file_type"] == "document":
            await cb.message.answer_document(m["file_id"], caption=f"{prefix}{m['message_text']}")
        else:
            await cb.message.answer(f"{prefix}{m['message_text']}")
            
    await cb.message.answer("<b>--- ПЕРЕПИСКА С АРБИТРОМ ---</b>", parse_mode="HTML")
    arb_msgs = supabase.table("arbiter_messages").select("*").eq("deal_code", deal_code).order("created_at").execute()
    for m in arb_msgs.data:
        prefix = f"[{m['sender_id']}]: "
        if m["file_type"] == "photo":
            await cb.message.answer_photo(m["file_id"], caption=f"{prefix}{m['message_text']}")
        elif m["file_type"] == "document":
            await cb.message.answer_document(m["file_id"], caption=f"{prefix}{m['message_text']}")
        else:
            await cb.message.answer(f"{prefix}{m['message_text']}")
            
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="💬 Написать покупателю", callback_data=f"arb_msg_buyer:{deal_code}"),
        InlineKeyboardButton(text="💬 Написать продавцу", callback_data=f"arb_msg_seller:{deal_code}")
    )
    kb.row(InlineKeyboardButton(text="✅ Вернуть Покупателю", callback_data=f"arb_dec_buyer:{deal_code}"))
    kb.row(InlineKeyboardButton(text="✅ Отдать Продавцу", callback_data=f"arb_dec_seller:{deal_code}"))
    kb.row(InlineKeyboardButton(text="🤝 Разделить 50/50", callback_data=f"arb_dec_split:{deal_code}"))
    
    await cb.message.answer("⚖️ <b>Управление арбитражем:</b>", reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()

# ================= СВЯЗЬ С АРБИТРОМ =================

@router.callback_query(F.data.startswith("arb_msg_buyer:") | F.data.startswith("arb_msg_seller:"))
async def arbiter_send_msg_start(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID: return
    
    action, deal_code = cb.data.split(":")
    target_role = "buyer" if action == "arb_msg_buyer" else "seller"
    
    res = supabase.table("deals").select("creator_id, creator_role, partner_id").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    target_id = buyer_id if target_role == "buyer" else seller_id
    
    await state.update_data(target_id=target_id, deal_code=deal_code)
    await state.set_state(ArbiterReply.waiting_message)
    
    role_name = "Покупателю" if target_role == "buyer" else "Продавцу"
    await cb.message.answer(f"✍️ Введите сообщение, которое хотите отправить {role_name}:")
    await cb.answer()

@router.message(ArbiterReply.waiting_message)
async def arbiter_send_msg_process(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    target_id = data["target_id"]
    deal_code = data["deal_code"]
    
    text_to_send = f"⚖️ <b>Вам пришло сообщение от арбитража:</b>\n\n{message.text}"
    
    # Сохраняем в БД (добавь эту строку, чтобы твое сообщение было в истории)
    supabase.table("arbiter_messages").insert({
        "deal_code": deal_code,
        "sender_id": ADMIN_ID, # Твой ID
        "message_text": f"[АРБИТР -> {target_id}]: {message.text}",
        "file_type": "text"
    }).execute()
    
    try:
        await message.bot.send_message(target_id, text_to_send, parse_mode="HTML")
        await message.reply("✅ Сообщение отправлено стороне.")
    except Exception as e:
        await message.reply(f"❌ Ошибка отправки: {e}")
        
    await state.clear()

# ================= РЕШЕНИЯ АРБИТРА =================

# --- Возврат покупателю (97%) ---
# --- Возврат покупателю (97%) ---
@router.callback_query(F.data.startswith("arb_dec_buyer:"))
async def arbiter_decision_buyer(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    deal_code = cb.data.split(":")[1]
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    refund = deal["amount"] * 0.98
    
    supabase.rpc("add_balance", {"p_user_id": buyer_id, "p_amount": refund}).execute()
    supabase.table("deals").update({"status": "resolved_buyer", "dispute_status": "resolved"}).eq("deal_code", deal_code).execute()
    
    # Уведомление покупателю
    await cb.bot.send_message(
        buyer_id, 
        f"⚖️ Арбитраж по сделке <code>{deal_code}</code> завершен в вашу пользу. Вам начислено {refund:.2f} USDT (за вычетом 3% сервисного сбора).", 
        parse_mode="HTML"
    )
    # Уведомление продавцу
    await cb.bot.send_message(
        seller_id, 
        f"⚖️ Арбитраж по сделке <code>{deal_code}</code> завершен в пользу Покупателя. Вам ничего не начислено.", 
        parse_mode="HTML"
    )
    
    await cb.message.edit_text("✅ Спор закрыт в пользу Покупателя.")
    await cb.answer()

# --- Отдать продавцу (97%) ---
@router.callback_query(F.data.startswith("arb_dec_seller:"))
async def arbiter_decision_seller(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    deal_code = cb.data.split(":")[1]
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    payout = deal["amount"] * 0.98
    
    supabase.rpc("add_balance", {"p_user_id": seller_id, "p_amount": payout}).execute()
    supabase.table("deals").update({"status": "resolved_seller", "dispute_status": "resolved"}).eq("deal_code", deal_code).execute()
    
    # Уведомление продавцу
    await cb.bot.send_message(
        seller_id, 
        f"⚖️ Арбитраж по сделке <code>{deal_code}</code> завершен в вашу пользу. Вам начислено {payout:.2f} USDT (за вычетом 3% сервисного сбора).", 
        parse_mode="HTML"
    )
    # Уведомление покупателю
    await cb.bot.send_message(
        buyer_id, 
        f"⚖️ Арбитраж по сделке <code>{deal_code}</code> завершен в пользу Продавца. Вам ничего не начислено.", 
        parse_mode="HTML"
    )
    
    await cb.message.edit_text("✅ Спор закрыт в пользу Продавца.")
    await cb.answer()

# --- Разделить 50/50 (по 48.5%) ---
@router.callback_query(F.data.startswith("arb_dec_split:"))
async def arbiter_decision_split(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID: return
    deal_code = cb.data.split(":")[1]
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    half = math.floor((deal["amount"] * 0.98 / 2) * 100) / 100
    
    supabase.rpc("add_balance", {"p_user_id": buyer_id, "p_amount": half}).execute()
    supabase.rpc("add_balance", {"p_user_id": seller_id, "p_amount": half}).execute()
    
    supabase.table("deals").update({"status": "resolved_split", "dispute_status": "resolved"}).eq("deal_code", deal_code).execute()
    
    # Уведомление обоим
    text_to_both = (
        f"⚖️ Арбитраж по сделке <code>{deal_code}</code> завершен (50/50). "
        f"Вам начислено {half:.2f} USDT (за вычетом 3% сервисного сбора)."
    )
    await cb.bot.send_message(buyer_id, text_to_both, parse_mode="HTML")
    await cb.bot.send_message(seller_id, text_to_both, parse_mode="HTML")
    
    await cb.message.edit_text("✅ Спор закрыт в пропорции 50/50, средства начислены сторонам.")
    await cb.answer()

# ================= ТАЙМЕР АВТООТМЕНЫ =================

async def cancel_deal_timer(deal_code: str, bot):
    await asyncio.sleep(15 * 60) # 15 минут
    
    res = supabase.table("deals").select("status, creator_id, partner_id").eq("deal_code", deal_code).execute()
    if not res.data: return
    deal = res.data[0]
    
    if deal["status"] == "waiting_partner":
        supabase.table("deals").update({"status": "cancelled"}).eq("deal_code", deal_code).execute()
        await bot.send_message(
            deal["creator_id"],
            f"⏳ <b>ВРЕМЯ ПРИГЛАШЕНИЯ ИСТЕКЛО</b>\n\nПартнёр не присоединился в течение 15 минут — сделка отменена автоматически.\nКод сделки: <code>{deal_code}</code>",
            parse_mode="HTML"
        )
        
@router.callback_query(F.data.startswith("deal_completed:"))
async def deal_completed_by_seller(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    user_id = cb.from_user.id
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    
    if user_id != seller_id:
        await cb.answer("❌ Только продавец может выполнить условия.", show_alert=True)
        return
        
    # Меняем статус
    supabase.table("deals").update({"status": "waiting_confirm"}).eq("deal_code", deal_code).execute()
    
    # Уведомляем продавца (как на твоем сообщении)
    await cb.message.edit_text(
        "⏳ Запрос на подтверждение отправлен покупателю. Ожидаем ответ.",
        parse_mode="HTML"
    )
    
    # Пишем покупателю (как на 3 скрине)
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="🔄 Все верно", callback_data=f"deal_confirm_done:{deal_code}"))
    kb.row(InlineKeyboardButton(text="🆘 Начать спор / арбитраж", callback_data=f"deal_dispute:{deal_code}"))
    
    text_to_buyer = (
        "✅ <b>ПРОДАВЕЦ ПОДТВЕРДИЛ ВЫПОЛНЕНИЕ</b>\n\n"
        "Покупатель, проверьте результат сделки.\n\n"
        f"Если всё выполнено корректно, нажмите «Все верно» — {deal['amount']:.2f} USDT будут переведены продавцу."
    )
    await cb.bot.send_message(buyer_id, text_to_buyer, reply_markup=kb.as_markup(), parse_mode="HTML")
    await cb.answer()
    
@router.callback_query(F.data.startswith("deal_confirm_done:"))
async def deal_buyer_confirm_step1(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    user_id = cb.from_user.id
    
    res = supabase.table("deals").select("creator_id, creator_role, partner_id, amount").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    
    if user_id != buyer_id:
        await cb.answer("❌ Только покупатель может подтвердить сделку.", show_alert=True)
        return
        
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="✅ Да, все верно", callback_data=f"deal_success:{deal_code}"))
    kb.row(InlineKeyboardButton(text="🆘 Начать спор / арбитраж", callback_data=f"deal_dispute:{deal_code}"))
    
    await cb.message.edit_text(
        "⚠️ <b>Точно ли вы хотите завершить сделку?</b>\n\n"
        f"После подтверждения {deal['amount']:.2f} USDT будут переведены продавцу.",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await cb.answer()
    
@router.callback_query(F.data.startswith("deal_success:"))
async def deal_success_final(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    
    # Начисляем продавцу 97% от суммы сделки (2% комиссия сервиса)
    seller_gets = deal["amount"] * 0.98
    
    supabase.rpc("add_balance", {"p_user_id": seller_id, "p_amount": seller_gets}).execute()
    supabase.table("deals").update({"status": "completed"}).eq("deal_code", deal_code).execute()
    
    await cb.message.edit_text(f"✅ Сделка <code>{deal_code}</code> успешно завершена! Продавец получил {seller_gets:.2f} USDT.", parse_mode="HTML")
    await cb.bot.send_message(seller_id, f"✅ Сделка <code>{deal_code}</code> завершена. Вам начислено {seller_gets:.2f} USDT (с учетом комиссии 3%).", parse_mode="HTML")
    await cb.answer()