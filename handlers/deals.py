import uuid
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
# ... твои импорты ...

class DealCreate(StatesGroup):
    choosing_role = State()
    entering_amount = State()
    choosing_commission = State()
    entering_terms = State()
    confirming = State()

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
        if amount <= 0: raise ValueError
    except ValueError:
        await message.reply("❌ Введите корректную сумму (например, 100 или 25.50):")
        return
    
    await state.update_data(amount=amount)
    
    kb = InlineKeyboardBuilder()
    # Создаем ряды кнопок по 3 и 2
    kb.row(
        InlineKeyboardButton(text="🚀 0%", callback_data="deal_comm:0"),
        InlineKeyboardButton(text="🚀 25%", callback_data="deal_comm:25"),
        InlineKeyboardButton(text="🚀 50%", callback_data="deal_comm:50")
    )
    kb.row(
        InlineKeyboardButton(text="🚀 75%", callback_data="deal_comm:75"),
        InlineKeyboardButton(text="🚀 100%", callback_data="deal_comm:100")
    )
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="deal_role:" + (await state.get_data()).get("role")))
    kb.row(InlineKeyboardButton(text="⚠️ Отмена", callback_data="menu_back"))
    
    await message.answer(
        "⚖️ <b>СОЗДАНИЕ СДЕЛКИ · ШАГ 3/6</b>\n\n"
        "<b>Комиссия сервиса</b>\n\n"
        f"Сумма сделки: {amount:.2f} USDT\n"
        "Комиссия: 3%\n"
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
    kb.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="menu_create_deal")) # В идеале вернуть на шаг 2, но для простоты так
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

# 6. ШАГ 6: Создание в БД и генерация ссылки (ждем колбек)
@router.callback_query(F.data == "deal_confirm", DealCreate.confirming)
async def deal_step6(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    
    deal_code = str(uuid.uuid4()).replace("-", "") # Уникальный код сделки
    role_text = "Покупатель" if data["role"] == "buyer" else "Продавец"
    partner_role = "Продавца" if data["role"] == "buyer" else "Покупателя"
    
    # Сохраняем в БД
    supabase.table("deals").insert({
        "deal_code": deal_code,
        "creator_id": cb.from_user.id,
        "creator_role": data["role"],
        "amount": data["amount"],
        "commission_percent": data["commission"],
        "terms": data["terms"],
        "status": "waiting_partner"
    }).execute()
    
    # Ссылка на бота (замени guysrobot на юз твоего бота)
    invite_link = f"https://t.me/guysrobot?start=deal_{deal_code}"
    
    # Текст как на 6 скрине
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
    
@router.callback_query(F.data.startswith("deal_accept:"))
async def deal_accept(cb: CallbackQuery):
    deal_code = cb.data.split(":")[1]
    
    # Записываем партнера
    supabase.table("deals").update({
        "partner_id": cb.from_user.id,
        "status": "waiting_payment"
    }).eq("deal_code", deal_code).execute()
    
    # Получаем данные сделки
    res = supabase.table("deals").select("*").eq("deal_code", deal_code).execute()
    deal = res.data[0]
    
    # Определяем, кто покупатель
    # Если создатель - buyer, то он платит. Если создатель - seller, то платит партнер (который сейчас нажал).
    buyer_id = deal["creator_id"] if deal["creator_role"] == "buyer" else deal["partner_id"]
    seller_id = deal["partner_id"] if deal["creator_role"] == "buyer" else deal["creator_id"]
    
    # 1. Сообщение для Продавца (как на 9 скрине)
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
    
    # 2. Сообщение для Покупателя (как на 8 скрине)
    kb = InlineKeyboardBuilder()
    # В будущем тут можно сделать списание с баланса, пока заглушка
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
    
    await cb.message.edit_text("✅ Вы приняли сделку! Ожидайте оплаты от партнёра.")
    await cb.answer()