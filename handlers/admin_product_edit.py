
@router.callback_query(F.data.startswith("open_prod_"), lambda call: call.from_user.id in ADMIN_IDS)
async def open_prod_manage(call: types.CallbackQuery, state: FSMContext):
    prod_id = int(call.data.split("_")[2])
    product = await get_product(prod_id)
    
    if not product:
        await call.answer("Товар не найден", show_alert=True)
        return

    # Helper to format display
    crypto_price = f" / {product['price_crypto']}$" if product['price_crypto'] else ""
    terms = product['purchase_terms_url'] if product['purchase_terms_url'] else "Нет"
    
    text = (
        f"<b>📦 Управление товаром: {html.escape(product['name'])}</b>\n\n"
        f"📝 <b>Описание:</b>\n{html.escape(product['description'])}\n\n"
        f"💰 <b>Цена:</b> {product['price']}₽{crypto_price}\n"
        f"🛡 <b>Гарантия:</b> {html.escape(product['warranty'])}\n"
        f"📄 <b>Условия:</b> {html.escape(terms)}\n"
        f"🖼 <b>Картинка:</b> {'Есть' if product['image'] else 'Нет'}"
    )
    
    kb = admin_product_manage_kb(prod_id, product['category_id'])
    
    # Try to edit text, if fail (e.g. photo was present before), delete and send new
    try:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await call.message.delete()
        await call.message.answer(text, reply_markup=kb, parse_mode="HTML")

@router.callback_query(F.data.startswith("edit_prod_"), lambda call: call.from_user.id in ADMIN_IDS)
async def start_edit_product(call: types.CallbackQuery, state: FSMContext):
    parts = call.data.split("_")
    # Format: edit_prod_{field}_{id}
    # Fields: name, desc, price, crypto, image, warranty, terms
    field_alias = parts[2]
    prod_id = int(parts[3])
    
    await state.update_data(editing_product_id=prod_id)
    
    msg_map = {
        "name": ("Введите новое название:", ProductEditStates.waiting_for_new_name),
        "desc": ("Введите новое описание:", ProductEditStates.waiting_for_new_description),
        "price": ("Введите новую цену (RUB):", ProductEditStates.waiting_for_new_price),
        "crypto": ("Введите новую цену (Crypto) или 0:", ProductEditStates.waiting_for_new_crypto),
        "image": ("Отправьте новое фото (или 'нет' для удаления):", ProductEditStates.waiting_for_new_image),
        "warranty": ("Введите новую гарантию:", ProductEditStates.waiting_for_new_warranty),
        "terms": ("Введите новую ссылку на условия (или 'нет'):", ProductEditStates.waiting_for_new_terms_url),
    }
    
    if field_alias in msg_map:
        text, next_state = msg_map[field_alias]
        await call.message.answer(text, reply_markup=cancel_kb())
        await state.set_state(next_state)
        await call.answer()
    else:
        await call.answer("Неизвестное поле", show_alert=True)

# --- Edit Handlers ---

@router.message(ProductEditStates.waiting_for_new_name, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_name(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await update_product_and_return(message, state, "name", message.text)

@router.message(ProductEditStates.waiting_for_new_description, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_desc(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await update_product_and_return(message, state, "description", message.text)

@router.message(ProductEditStates.waiting_for_new_price, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_price(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    try:
        price = float(message.text)
        if price < 0: raise ValueError
        await update_product_and_return(message, state, "price", price)
    except ValueError:
        await message.answer("Введите корректное число (>= 0).")

@router.message(ProductEditStates.waiting_for_new_crypto, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_crypto(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    val = message.text.strip()
    if val in ['0', 'нет', '-']: val = None
    await update_product_and_return(message, state, "price_crypto", val)

@router.message(ProductEditStates.waiting_for_new_warranty, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_warranty(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await update_product_and_return(message, state, "warranty", message.text)

@router.message(ProductEditStates.waiting_for_new_terms_url, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_terms(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    val = message.text.strip()
    if val.lower() in ['нет', 'no', '-', 'none']: val = None
    await update_product_and_return(message, state, "purchase_terms_url", val)

@router.message(ProductEditStates.waiting_for_new_image, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_new_image(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return
        
    val = None
    if message.photo:
        val = message.photo[-1].file_id
    elif message.text and message.text.lower() in ['нет', 'no', 'delete']:
        val = None
    else:
        await message.answer("Отправьте фото или напишите 'нет'.")
        return

    await update_product_and_return(message, state, "image", val)

# Helpers for Edit
async def check_cancel_edit(message, state):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return True
    return False

async def update_product_and_return(message, state, field, value):
    data = await state.get_data()
    prod_id = data.get("editing_product_id")
    if not prod_id:
        await message.answer("Ошибка контекста.")
        await state.clear()
        return

    success = await update_product_field(prod_id, field, value)
    if success:
        await message.answer("✅ Изменения сохранены!")
    else:
        await message.answer("❌ Ошибка при обновлении.")
    
    # Return to product manage menu
    # Need to simulate the callback query handling or just send the message
    product = await get_product(prod_id)
    if product:
        # Re-render menu
        crypto_price = f" / {product['price_crypto']}$" if product['price_crypto'] else ""
        terms = product['purchase_terms_url'] if product['purchase_terms_url'] else "Нет"
        
        text = (
            f"<b>📦 Управление товаром: {html.escape(product['name'])}</b>\n\n"
            f"📝 <b>Описание:</b>\n{html.escape(product['description'])}\n\n"
            f"💰 <b>Цена:</b> {product['price']}₽{crypto_price}\n"
            f"🛡 <b>Гарантия:</b> {html.escape(product['warranty'])}\n"
            f"📄 <b>Условия:</b> {html.escape(terms)}\n"
            f"🖼 <b>Картинка:</b> {'Есть' if product['image'] else 'Нет'}"
        )
        kb = admin_product_manage_kb(prod_id, product['category_id'])
        await message.answer(text, reply_markup=kb, parse_mode="HTML")
    
    await state.clear()
