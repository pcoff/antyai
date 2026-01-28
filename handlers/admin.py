from aiogram import Router, types, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
import html
from datetime import datetime, timedelta
from config import ADMIN_IDS
from database import (
    add_category, get_categories, delete_category,
    add_product, get_products, delete_product,
    add_items, get_subscription_requests,
    add_promocode, get_promocodes, delete_promocode,
    get_all_users_list, get_buyers_list, get_promo_buyers_list,
    set_user_block_status, get_user_block_status, get_user,
    get_users_count_in_range, get_blocked_users, get_top_buyers,
    get_promocode_by_id, update_promocode_value,
    get_category, get_product, update_promocode_scope, update_promocode_type,
    get_promocode_stats, get_promocode_usage_users, get_promocode_usage_orders,
    update_promocode_limit, get_all_products, get_all_disputes, get_dispute, close_dispute,
    get_financial_stats, get_top_promocodes, update_product_field, get_products_with_counts,
    set_admin_notification_mode, get_admin_notification_mode,
    get_admins_with_notifications, get_order_with_details,
    get_stock_notifications, clear_stock_notifications, get_products_waiting_counts,
    get_all_tickets, get_ticket, close_ticket
)
from keyboards import (
    admin_menu, cancel_kb, admin_categories_kb,
    admin_products_select_cat_kb, admin_products_kb,
    admin_promocodes_kb, admin_promo_type_kb, admin_promo_scope_kb,
    main_menu, admin_users_kb, admin_messages_kb, admin_confirm_broadcast_kb,
    admin_promo_details_kb, admin_disputes_list_kb, admin_dispute_actions_kb,
    admin_stats_kb, admin_stats_back_kb, admin_product_manage_kb, admin_stock_monitoring_kb,
    admin_notifications_kb, product_open_kb,
    admin_tickets_list_kb, admin_ticket_actions_kb
)
from states import ProductStates, CategoryStates, StockStates, PromoStates, BlockUserStates, AdminMessageStates, AdminDisputeStates, ProductEditStates, AdminTicketStates

router = Router()

@router.message(F.text == "⚖️ Споры", lambda msg: msg.from_user.id in ADMIN_IDS)
async def admin_disputes_list(message: types.Message):
    disputes = await get_all_disputes(status='open')
    if not disputes:
        await message.answer("Активных споров нет.")
        return
    await message.answer("Активные споры:", reply_markup=admin_disputes_list_kb(disputes))

@router.callback_query(F.data == "admin_disputes_list", lambda call: call.from_user.id in ADMIN_IDS)
async def admin_disputes_list_cb(call: types.CallbackQuery):
    disputes = await get_all_disputes(status='open')
    if not disputes:
        await call.message.delete()
        await call.message.answer("Активных споров нет.", reply_markup=admin_menu())
        await call.answer()
        return
    await call.message.edit_text("Активные споры:", reply_markup=admin_disputes_list_kb(disputes))
    await call.answer()

@router.callback_query(F.data.startswith("adm_dispute_"), lambda call: call.from_user.id in ADMIN_IDS)
async def admin_dispute_details(call: types.CallbackQuery):
    did = int(call.data.split("_")[2])
    dispute = await get_dispute(did)
    if not dispute:
        await call.answer("Спор не найден.")
        return
    
    text = (
        f"<b>Спор #{dispute['id']}</b>\n"
        f"👤 Пользователь: @{html.escape(dispute['username'])} (ID: {dispute['telegram_id']})\n"
        f"📦 Товар: {html.escape(dispute['product_name'])} ({dispute['price']}₽)\n"
        f"📅 Дата покупки: {dispute['purchase_date']}\n\n"
        f"❓ <b>Причина спора:</b>\n{html.escape(dispute['reason'])}\n\n"
        f"Статус: {dispute['status']}"
    )
    
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_dispute_actions_kb(did))
    await call.answer()

@router.callback_query(F.data.startswith("adm_reply_dispute_"), lambda call: call.from_user.id in ADMIN_IDS)
async def admin_start_reply_dispute(call: types.CallbackQuery, state: FSMContext):
    did = int(call.data.split("_")[3])
    await state.update_data(current_dispute_id=did)
    await call.message.answer("Введите ответ пользователю (спор будет закрыт после ответа):", reply_markup=cancel_kb())
    await state.set_state(AdminDisputeStates.waiting_for_reply)
    await call.answer()

@router.message(AdminDisputeStates.waiting_for_reply, lambda msg: msg.from_user.id in ADMIN_IDS)
async def admin_finish_reply_dispute(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    did = data.get("current_dispute_id")
    
    dispute = await get_dispute(did)
    if not dispute:
        await message.answer("Спор не найден.")
        await state.clear()
        return

    # Update DB
    await close_dispute(did, message.text)
    
    # Notify User
    try:
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        # We need the bot instance to send message, but in handler we use message.bot
        user_tg_id = dispute['telegram_id']
        await message.bot.send_message(
            user_tg_id,
            f"🔔 <b>Ответ на спор #{did}</b>\n\n"
            f"👮 Администратор: {message.text}\n\n"
            f"Статус спора: Закрыт.",
            parse_mode="HTML"
        )
        await message.answer("Ответ отправлен пользователю. Спор закрыт.")
    except Exception as e:
        await message.answer(f"Спор закрыт в БД, но не удалось отправить сообщение пользователю: {e}")
    
    await state.clear()
    await admin_disputes_list(message)

# --- Tickets Management ---

@router.message(F.text == "📞 Тикеты", lambda msg: msg.from_user.id in ADMIN_IDS)
async def admin_tickets_list(message: types.Message):
    tickets = await get_all_tickets(status='open')
    if not tickets:
        await message.answer("Активных тикетов нет.")
        return
    await message.answer("Активные тикеты:", reply_markup=admin_tickets_list_kb(tickets))

@router.callback_query(F.data == "admin_tickets_list", lambda call: call.from_user.id in ADMIN_IDS)
async def admin_tickets_list_cb(call: types.CallbackQuery):
    tickets = await get_all_tickets(status='open')
    if not tickets:
        await call.message.delete()
        await call.message.answer("Активных тикетов нет.", reply_markup=admin_menu())
        await call.answer()
        return
    await call.message.edit_text("Активные тикеты:", reply_markup=admin_tickets_list_kb(tickets))
    await call.answer()

@router.callback_query(F.data.startswith("adm_ticket_"), lambda call: call.from_user.id in ADMIN_IDS)
async def admin_ticket_details(call: types.CallbackQuery):
    tid = int(call.data.split("_")[2])
    ticket = await get_ticket(tid)
    if not ticket:
        await call.answer("Тикет не найден.")
        return
    
    text = (
        f"<b>Тикет #{ticket['id']}</b>\n"
        f"👤 Пользователь: @{html.escape(ticket['username'] or 'NoUsername')} (ID: {ticket['telegram_id']})\n"
        f"📅 Дата: {ticket['created_at']}\n\n"
        f"❓ <b>Сообщение:</b>\n{html.escape(ticket['message'])}\n\n"
        f"Статус: {ticket['status']}"
    )
    
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_ticket_actions_kb(tid))
    await call.answer()

@router.callback_query(F.data.startswith("adm_reply_ticket_"), lambda call: call.from_user.id in ADMIN_IDS)
async def admin_start_reply_ticket(call: types.CallbackQuery, state: FSMContext):
    tid = int(call.data.split("_")[3])
    await state.update_data(current_ticket_id=tid)
    await call.message.answer("Введите ответ пользователю (тикет будет закрыт после ответа):", reply_markup=cancel_kb())
    await state.set_state(AdminTicketStates.waiting_for_reply)
    await call.answer()

@router.message(AdminTicketStates.waiting_for_reply, lambda msg: msg.from_user.id in ADMIN_IDS)
async def admin_finish_reply_ticket(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    tid = data.get("current_ticket_id")
    
    ticket = await get_ticket(tid)
    if not ticket:
        await message.answer("Тикет не найден.")
        await state.clear()
        return

    # Update DB
    await close_ticket(tid, message.text)
    
    # Notify User
    try:
        user_tg_id = ticket['telegram_id']
        await message.bot.send_message(
            user_tg_id,
            f"🔔 <b>Ответ на тикет #{tid}</b>\n\n"
            f"👮 Администратор: {message.text}\n\n"
            f"Статус тикета: Закрыт.",
            parse_mode="HTML"
        )
        await message.answer("Ответ отправлен пользователю. Тикет закрыт.")
    except Exception as e:
        await message.answer(f"Тикет закрыт в БД, но не удалось отправить сообщение пользователю: {e}")
    
    await state.clear()
    await admin_tickets_list(message)

# --- Admin Menu ---
@router.message(F.command == "admin", lambda msg: msg.from_user.id in ADMIN_IDS)
async def admin_panel(message: types.Message):
    await message.answer("Добро пожаловать в админ панель!", reply_markup=admin_menu())

@router.message(F.text == "🔙 В главное меню", lambda msg: msg.from_user.id in ADMIN_IDS)
async def admin_back_main(message: types.Message):
    await message.answer("Главное меню", reply_markup=main_menu(is_admin=True))

@router.callback_query(F.data == "admin_home", lambda call: call.from_user.id in ADMIN_IDS)
async def admin_home_cb(call: types.CallbackQuery):
    await call.message.delete()
    await call.message.answer("Админ панель", reply_markup=admin_menu())
    await call.answer()

# --- Categories Management ---
@router.message(F.text == "➕ Категории", lambda msg: msg.from_user.id in ADMIN_IDS)
async def manage_categories(message: types.Message):
    cats = await get_categories()
    await message.answer("Управление категориями:", reply_markup=admin_categories_kb(cats))

@router.callback_query(F.data == "add_category", lambda call: call.from_user.id in ADMIN_IDS)
async def start_add_category(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Введите название новой категории:", reply_markup=cancel_kb())
    await state.set_state(CategoryStates.waiting_for_name)
    await call.answer()

@router.message(CategoryStates.waiting_for_name, lambda msg: msg.from_user.id in ADMIN_IDS)
async def finish_add_category(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return
    
    success = await add_category(message.text)
    if success:
        await message.answer(f"Категория '{message.text}' добавлена!")
    else:
        await message.answer("Ошибка: Категория с таким названием уже существует.")
    
    await state.clear()
    await manage_categories(message)

@router.callback_query(F.data.startswith("del_category_"), lambda call: call.from_user.id in ADMIN_IDS)
async def process_del_category(call: types.CallbackQuery):
    cat_id = int(call.data.split("_")[2])
    await delete_category(cat_id)
    await call.answer("Категория удалена")
    cats = await get_categories()
    await call.message.edit_reply_markup(reply_markup=admin_categories_kb(cats))

# --- Products Management ---
@router.message(F.text == "📦 Товары", lambda msg: msg.from_user.id in ADMIN_IDS)
async def manage_products(message: types.Message):
    cats = await get_categories()
    if not cats:
        await message.answer("Сначала создайте категории!")
        return
    await message.answer("Выберите категорию для управления товарами:", reply_markup=admin_products_select_cat_kb(cats))

@router.callback_query(F.data.startswith("select_cat_prod_"), lambda call: call.from_user.id in ADMIN_IDS)
async def show_products_in_cat(call: types.CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split("_")[3])
    await state.update_data(current_category_id=cat_id)
    
    products = await get_products(cat_id)
    await call.message.edit_text("Товары в категории:", reply_markup=admin_products_kb(products))
    await call.answer()

@router.callback_query(F.data == "add_product", lambda call: call.from_user.id in ADMIN_IDS)
async def start_add_product(call: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    cat_id = data.get("current_category_id")
    if not cat_id:
        await call.answer("Ошибка контекста", show_alert=True)
        return
        
    await call.message.answer("Введите название товара:", reply_markup=cancel_kb())
    await state.set_state(ProductStates.waiting_for_name)
    await call.answer()

@router.message(ProductStates.waiting_for_name, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_name_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await state.update_data(prod_name=message.text)
    await message.answer("Введите описание товара:")
    await state.set_state(ProductStates.waiting_for_description)

@router.message(ProductStates.waiting_for_description, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_desc_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await state.update_data(prod_desc=message.text)
    await message.answer("Введите цену (RUB):")
    await state.set_state(ProductStates.waiting_for_price)

@router.message(ProductStates.waiting_for_price, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_price_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    try:
        price = float(message.text)
        if price < 0:
            raise ValueError("Negative price")
    except ValueError:
        await message.answer("Пожалуйста, введите корректное положительное число.")
        return
    await state.update_data(prod_price=price)
    await message.answer("Введите цену в крипте (или 0, или строку вида '1.5 USDT'):")
    await state.set_state(ProductStates.waiting_for_price_crypto)

@router.message(ProductStates.waiting_for_price_crypto, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_crypto_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await state.update_data(prod_crypto=message.text)
    await message.answer("Отправьте изображение товара (или напишите 'нет'):")
    await state.set_state(ProductStates.waiting_for_image)

@router.message(ProductStates.waiting_for_image, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_image_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    if message.photo:
        image_id = message.photo[-1].file_id
    else:
        image_id = None
    
    await state.update_data(prod_image=image_id)
    await message.answer("Введите информацию о гарантии (например, '24 часа'):")
    await state.set_state(ProductStates.waiting_for_warranty)

@router.message(ProductStates.waiting_for_warranty, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_warranty_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    await state.update_data(prod_warranty=message.text)
    await message.answer("Введите ссылку на условия покупки (Telegraph) или напишите 'нет':")
    await state.set_state(ProductStates.waiting_for_terms_url)

@router.message(ProductStates.waiting_for_terms_url, lambda msg: msg.from_user.id in ADMIN_IDS)
async def product_terms_url_chosen(message: types.Message, state: FSMContext):
    if await check_cancel_edit(message, state): return
    terms_url = message.text.strip()
    if terms_url.lower() in ['нет', 'no', '-', 'none']:
        terms_url = None
        
    data = await state.get_data()
    cat_id = data['current_category_id']
    
    await add_product(
        cat_id, data['prod_name'], data['prod_desc'], 
        data['prod_price'], data['prod_crypto'], 
        data['prod_image'], data['prod_warranty'],
        terms_url
    )
    
    await message.answer(f"Товар '{data['prod_name']}' добавлен!")
    await state.clear()
    
    # Return to product list
    # Ideally we should simulate the flow back, but just showing admin panel is safer/easier
    await admin_panel(message)

@router.callback_query(F.data.startswith("del_product_"), lambda call: call.from_user.id in ADMIN_IDS)
async def process_del_product(call: types.CallbackQuery):
    pid = int(call.data.split("_")[2])
    await delete_product(pid)
    await call.answer("Товар удален")
    # Refresh logic is tricky without knowing category, but we can just go back
    await call.message.edit_text("Товар удален. Вернитесь назад.", reply_markup=None)

# --- Upload Items (Stock) ---
@router.message(F.text == "📥 Загрузить товар", lambda msg: msg.from_user.id in ADMIN_IDS)
async def start_add_items(message: types.Message):
    cats = await get_categories()
    await message.answer("Выберите категорию товара:", reply_markup=admin_products_select_cat_kb(cats, "stock_cat"))

@router.callback_query(F.data.startswith("stock_cat_"), lambda call: call.from_user.id in ADMIN_IDS)
async def stock_cat_selected(call: types.CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split("_")[2])
    products = await get_products(cat_id)
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    for prod_id, name, _ in products:
        builder.button(text=name, callback_data=f"stock_prod_{prod_id}")
    builder.adjust(1)
    
    await call.message.edit_text("Выберите товар для загрузки данных:", reply_markup=builder.as_markup())
    await call.answer()

@router.callback_query(F.data.startswith("stock_prod_"), lambda call: call.from_user.id in ADMIN_IDS)
async def stock_prod_selected(call: types.CallbackQuery, state: FSMContext):
    prod_id = int(call.data.split("_")[2])
    await state.update_data(stock_prod_id=prod_id)
    
    await call.message.answer("Отправьте данные (строки) для загрузки. Каждая строка - отдельный товар.", reply_markup=cancel_kb())
    await state.set_state(StockStates.waiting_for_data)
    await call.answer()

# --- Product Editing ---

@router.callback_query(F.data.startswith("open_prod_"), lambda call: call.from_user.id in ADMIN_IDS)
async def open_prod_manage(call: types.CallbackQuery, state: FSMContext):
    prod_id = int(call.data.split("_")[2])
    product = await get_product(prod_id)
    
    if not product:
        await call.answer("Товар не найден", show_alert=True)
        return

    # Helper to format display
    crypto_price = ""
    if product['price_crypto']:
        val_str = str(product['price_crypto']).strip()
        if "$" not in val_str:
             crypto_price = f" / {val_str}$"
        else:
             crypto_price = f" / {val_str}"
             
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
    await call.answer()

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
    product = await get_product(prod_id)
    if product:
        # Re-render menu
        crypto_price = ""
        if product['price_crypto']:
            val_str = str(product['price_crypto']).strip()
            if "$" not in val_str:
                 crypto_price = f" / {val_str}$"
            else:
                 crypto_price = f" / {val_str}"
                 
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
    # await call.answer() - 'call' is not defined here as this is called from message handlers

@router.message(StockStates.waiting_for_data, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_stock_data(message: types.Message, state: FSMContext):
    if message.text and (message.text == "🔙 В главное меню" or message.text == "❌ Отмена"):
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    prod_id = data['stock_prod_id']
    items = []

    if message.document:
        try:
            file = await message.bot.get_file(message.document.file_id)
            from io import BytesIO
            content = BytesIO()
            await message.bot.download_file(file.file_path, content)
            text_content = content.getvalue().decode('utf-8')
            items = [line.strip() for line in text_content.split("\n") if line.strip()]
        except Exception as e:
            await message.answer(f"Ошибка при чтении файла: {e}")
            return
    elif message.text:
        items = [line.strip() for line in message.text.split("\n") if line.strip()]
    else:
        await message.answer("Пожалуйста, отправьте текст или .txt файл.")
        return
    
    if items:
        await add_items(prod_id, items)
        await message.answer(f"Загружено {len(items)} позиций.")
        # Notify subscribers that this product is back in stock
        try:
            subs = await get_stock_notifications(prod_id)
            if subs:
                product = await get_product(prod_id)
                name = html.escape(product['name']) if product else "товар"
                for row in subs:
                    tid = row['telegram_id'] if isinstance(row, dict) or hasattr(row, '__getitem__') else row[0]
                    try:
                        await message.bot.send_message(
                            tid,
                            f"🔔 Товар «{name}» снова в наличии! Успей купить, пока есть.",
                            reply_markup=product_open_kb(prod_id)
                        )
                    except Exception:
                        pass
                await clear_stock_notifications(prod_id)
        except Exception:
            # Silently ignore notification errors to not break admin flow
            pass
    else:
        await message.answer("Пустые данные.")
        
    await state.clear()
    await admin_panel(message)

# --- Requests ---
@router.message(F.text == "📋 Запросы", lambda msg: msg.from_user.id in ADMIN_IDS)
async def show_requests(message: types.Message):
    reqs = await get_subscription_requests()
    if not reqs:
        await message.answer("Нет новых запросов.")
        return
        
    text = f"<b>Запросы пользователей (последние {min(len(reqs), 20)}):</b>\n\n"
    for r in reqs[:20]:
        text += f"From @{html.escape(r['username'])} (ID: {r['telegram_id']}):\n{html.escape(r['request_text'])}\n\n"
    
    await message.answer(text, parse_mode="HTML")

# --- Promocodes Management ---
@router.message(F.text == "🎟 Промокоды", lambda msg: msg.from_user.id in ADMIN_IDS)
async def manage_promocodes(message: types.Message):
    promos = await get_promocodes()
    await message.answer(
        "Управление промокодами.",
        reply_markup=admin_promocodes_kb(promos)
    )

@router.callback_query(F.data == "add_promo", lambda call: call.from_user.id in ADMIN_IDS)
async def start_add_promo(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Введите код промокода (например, SALE2024):", reply_markup=cancel_kb())
    await state.set_state(PromoStates.waiting_for_code)
    await call.answer()

@router.message(PromoStates.waiting_for_code, lambda msg: msg.from_user.id in ADMIN_IDS)
async def promo_code_chosen(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return
    
    code = message.text.strip().upper()
    await state.update_data(code=code)
    await message.answer(f"Код: {code}\nВыберите тип скидки:", reply_markup=admin_promo_type_kb())
    await state.set_state(PromoStates.waiting_for_type)

@router.callback_query(PromoStates.waiting_for_type, lambda call: call.from_user.id in ADMIN_IDS)
async def promo_type_chosen(call: types.CallbackQuery, state: FSMContext):
    p_type = call.data.replace("promo_type_", "")
    await state.update_data(discount_type=p_type)
    
    msg_text = "Введите значение скидки"
    if p_type == "percent":
        msg_text += " в процентах (например, 10 для 10%):"
    elif p_type == "fixed_rub":
        msg_text += " в рублях (например, 100):"
    elif p_type == "fixed_usd":
        msg_text += " в крипте (например, 1.5):"
    elif p_type == "fixed_both":
        msg_text += " в формате RUB:CRYPTO (например, 100:1.5):"
        
    await call.message.edit_text(msg_text, reply_markup=None)
    await state.set_state(PromoStates.waiting_for_value)
    await call.answer()

@router.message(PromoStates.waiting_for_value, lambda msg: msg.from_user.id in ADMIN_IDS)
async def promo_value_chosen(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return
    
    data = await state.get_data()
    p_type = data['discount_type']
    
    try:
        val_rub = 0.0
        val_crypto = 0.0
        val_percent = 0.0
        
        if p_type == "fixed_both":
            parts = message.text.split(":")
            val_rub = float(parts[0])
            val_crypto = float(parts[1])
        elif p_type == "percent":
            val_percent = float(message.text)
        elif p_type == "fixed_rub":
            val_rub = float(message.text)
        elif p_type == "fixed_usd":
            val_crypto = float(message.text)
            
        if val_rub < 0 or val_crypto < 0 or val_percent < 0:
             raise ValueError("Negative value")
             
    except ValueError:
        await message.answer("Ошибка формата числа. Пожалуйста, введите положительное число.")
        return

    await state.update_data(val_rub=val_rub, val_crypto=val_crypto, val_percent=val_percent)
    
    if data.get('edit_promo_id'):
        # We are in edit type mode
        pid = data['edit_promo_id']
        await update_promocode_type(pid, data['discount_type'])
        await update_promocode_value(pid, val_rub, val_crypto, val_percent)
        
        await message.answer("✅ Тип и значение промокода обновлены!")
        await state.clear()
        
        # Show list or details? Details is better but we don't have callback here easily.
        # Just show list
        promos = await get_promocodes()
        await message.answer("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
        return

    await message.answer("Выберите область действия промокода:", reply_markup=admin_promo_scope_kb())
    await state.set_state(PromoStates.waiting_for_scope_type)

@router.callback_query(PromoStates.waiting_for_scope_type, lambda call: call.from_user.id in ADMIN_IDS)
async def promo_scope_type_chosen(call: types.CallbackQuery, state: FSMContext):
    scope = call.data.replace("promo_scope_", "")
    await state.update_data(scope_type=scope)
    
    data = await state.get_data()

    if scope == "all":
        if data.get('edit_promo_id'):
             pid = data['edit_promo_id']
             await update_promocode_scope(pid, "promo_scope_all", "")
             await call.message.edit_text("✅ Область действия обновлена (Все товары)!", reply_markup=None)
             await state.clear()
             promos = await get_promocodes()
             await call.message.answer("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
             return

        # Finish add
        await add_promocode(
            data['code'], data['discount_type'],
            data['val_rub'], data['val_crypto'], data['val_percent'],
            "promo_scope_all", ""
        )
        await call.message.edit_text(f"Промокод {data['code']} добавлен (для всех)!", reply_markup=None)
        await state.clear()
        await call.message.answer("Промокод добавлен.", reply_markup=admin_menu())
    elif scope == "category":
        categories = await get_categories()
        await call.message.edit_text("Выберите категорию:", reply_markup=admin_products_select_cat_kb(categories, "promo_sel_cat"))
        await state.set_state(PromoStates.waiting_for_scope_id)
    elif scope == "product":
        categories = await get_categories()
        await call.message.edit_text("Выберите категорию товара:", reply_markup=admin_products_select_cat_kb(categories, "promo_sel_prod_cat"))
        await state.set_state(PromoStates.waiting_for_scope_id)
    
    await call.answer()

@router.callback_query(F.data.startswith("promo_sel_cat_"), PromoStates.waiting_for_scope_id)
async def promo_scope_cat_selected(call: types.CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split("_")[3])
    data = await state.get_data()
    
    if data.get('edit_promo_id'):
         pid = data['edit_promo_id']
         await update_promocode_scope(pid, "promo_scope_category", str(cat_id))
         await call.message.edit_text(f"✅ Область действия обновлена (Категория)!", reply_markup=None)
         await state.clear()
         promos = await get_promocodes()
         await call.message.answer("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
         return

    await add_promocode(
        data['code'], data['discount_type'],
        data['val_rub'], data['val_crypto'], data['val_percent'],
        "promo_scope_category", str(cat_id)
    )
    await call.message.edit_text(f"Промокод {data['code']} добавлен (для категории)!", reply_markup=None)
    await state.clear()
    await call.message.answer("Промокод добавлен.", reply_markup=admin_menu())

@router.callback_query(F.data.startswith("promo_sel_prod_cat_"), PromoStates.waiting_for_scope_id)
async def promo_scope_prod_cat_selected(call: types.CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split("_")[4])
    products = await get_products(cat_id)
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    for prod_id, name, _ in products:
        builder.button(text=name, callback_data=f"promo_sel_prod_final_{prod_id}")
    builder.adjust(1)
    
    await call.message.edit_text("Выберите товар:", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("promo_sel_prod_final_"), PromoStates.waiting_for_scope_id)
async def promo_scope_prod_selected(call: types.CallbackQuery, state: FSMContext):
    prod_id = int(call.data.split("_")[4])
    data = await state.get_data()
    
    if data.get('edit_promo_id'):
         pid = data['edit_promo_id']
         await update_promocode_scope(pid, "promo_scope_product", str(prod_id))
         await call.message.edit_text(f"✅ Область действия обновлена (Товар)!", reply_markup=None)
         await state.clear()
         promos = await get_promocodes()
         await call.message.answer("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
         return

    await add_promocode(
        data['code'], data['discount_type'],
        data['val_rub'], data['val_crypto'], data['val_percent'],
        "promo_scope_product", str(prod_id)
    )
    await call.message.edit_text(f"Промокод {data['code']} добавлен (для товара)!", reply_markup=None)
    await state.clear()
    await call.message.answer("Промокод добавлен.", reply_markup=admin_menu())

@router.callback_query(F.data == "admin_promocodes_list", lambda call: call.from_user.id in ADMIN_IDS)
async def show_promocodes_list(call: types.CallbackQuery):
    promos = await get_promocodes()
    await call.message.edit_text("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
    await call.answer()

@router.callback_query(lambda c: c.data.startswith("promo_") and len(c.data.split("_")) > 1 and c.data.split("_")[1].isdigit(), lambda call: call.from_user.id in ADMIN_IDS)
async def view_promo_details(call: types.CallbackQuery):
    try:
        pid = int(call.data.split("_")[1])
    except (IndexError, ValueError):
        await call.answer("Ошибка ID", show_alert=True)
        return

    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден", show_alert=True)
        promos = await get_promocodes()
        await call.message.edit_text("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
        return

    # Get stats
    stats = await get_promocode_stats(promo['code'])
    uses_count = stats['uses_count']
    total_lost = stats['total_lost'] or 0
    total_revenue = stats['total_revenue'] or 0

    val_str = ""
    if promo['discount_type'] == "percent":
        val_str = f"{promo['value_percent']}%"
    elif promo['discount_type'] == "fixed_rub":
        val_str = f"{promo['value_rub']} RUB"
    elif promo['discount_type'] == "fixed_usd":
        val_str = f"{promo['value_crypto']} Crypto"
    elif promo['discount_type'] == "fixed_both":
        val_str = f"{promo['value_rub']} RUB + {promo['value_crypto']} Crypto"

    type_map = {
        "percent": "Процент",
        "fixed_rub": "Сумма (RUB)",
        "fixed_usd": "Сумма (Crypto)",
        "fixed_both": "Сумма (RUB + Crypto)"
    }
    type_str = type_map.get(promo['discount_type'], promo['discount_type'])

    scope_str = ""
    if promo['scope_type'] == "promo_scope_all":
        scope_str = "Все товары"
    elif promo['scope_type'] == "promo_scope_category":
        try:
            cat_id = int(promo['scope_ids'])
            cat = await get_category(cat_id)
            name = cat['name'] if cat else f"ID: {cat_id} (Удалена)"
            scope_str = f"Категория: {name}"
        except (ValueError, TypeError):
            scope_str = f"Категория (Ошибка ID: {promo['scope_ids']})"
    elif promo['scope_type'] == "promo_scope_product":
        try:
            prod_id = int(promo['scope_ids'])
            prod = await get_product(prod_id)
            name = prod['name'] if prod else f"ID: {prod_id} (Удален)"
            scope_str = f"Товар: {name}"
        except (ValueError, TypeError):
            scope_str = f"Товар (Ошибка ID: {promo['scope_ids']})"
    
    limit_str = f"{promo['current_uses']} / " + (str(promo['max_uses']) if promo['max_uses'] > 0 else "∞")

    text = (
        f"🎟 <b>Промокод:</b> {promo['code']}\n"
        f"<b>Тип скидки:</b> {type_str}\n"
        f"<b>Значение:</b> {val_str}\n"
        f"<b>Область действия:</b> {scope_str}\n"
        f"<b>Использований:</b> {limit_str}\n"
        f"<b>Упущенная прибыль (скидки):</b> {total_lost:.2f} RUB\n"
        f"<b>Выручка с промокодом:</b> {total_revenue:.2f} RUB\n"
    )
    
    await call.message.edit_text(text, reply_markup=admin_promo_details_kb(pid), parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data.startswith("del_promo_"), lambda call: call.from_user.id in ADMIN_IDS)
async def process_del_promo(call: types.CallbackQuery):
    pid = int(call.data.split("_")[2])
    await delete_promocode(pid)
    await call.answer("Промокод удален")
    
    promos = await get_promocodes()
    await call.message.edit_text("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))

@router.callback_query(F.data.startswith("edit_promo_val_"), lambda call: call.from_user.id in ADMIN_IDS)
async def start_edit_promo_value(call: types.CallbackQuery, state: FSMContext):
    pid = int(call.data.split("_")[3])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return

    await state.update_data(edit_promo_id=pid, edit_promo_type=promo['discount_type'])
    
    msg_text = f"Введите новое значение для промокода {promo['code']}"
    p_type = promo['discount_type']
    if p_type == "percent":
        msg_text += " в процентах (например, 15):"
    elif p_type == "fixed_rub":
        msg_text += " в рублях (например, 200):"
    elif p_type == "fixed_usd":
        msg_text += " в крипте (например, 2.5):"
    elif p_type == "fixed_both":
        msg_text += " в формате RUB:CRYPTO (например, 150:2.0):"

    await call.message.answer(msg_text, reply_markup=cancel_kb())
    await state.set_state(PromoStates.waiting_for_edit_value)
    await call.answer()

@router.callback_query(F.data.startswith("edit_promo_type_"), lambda call: call.from_user.id in ADMIN_IDS)
async def start_edit_promo_type(call: types.CallbackQuery, state: FSMContext):
    pid = int(call.data.split("_")[3])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return
        
    await state.update_data(edit_promo_id=pid, code=promo['code']) # Store code for messages
    await call.message.edit_text("Выберите новый тип скидки:", reply_markup=admin_promo_type_kb())
    await state.set_state(PromoStates.waiting_for_type)
    await call.answer()

@router.callback_query(F.data.startswith("edit_promo_scope_"), lambda call: call.from_user.id in ADMIN_IDS)
async def start_edit_promo_scope(call: types.CallbackQuery, state: FSMContext):
    pid = int(call.data.split("_")[3])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return

    await state.update_data(edit_promo_id=pid, code=promo['code'])
    await call.message.edit_text("Выберите новую область действия:", reply_markup=admin_promo_scope_kb())
    await state.set_state(PromoStates.waiting_for_scope_type)
    await call.answer()

@router.callback_query(F.data.startswith("edit_promo_limit_"), lambda call: call.from_user.id in ADMIN_IDS)
async def start_edit_promo_limit(call: types.CallbackQuery, state: FSMContext):
    pid = int(call.data.split("_")[3])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return

    await state.update_data(edit_promo_id=pid)
    await call.message.answer(
        f"Введите новый лимит использований для промокода {promo['code']}.\n"
        "Введите 0 для бесконечного количества.",
        reply_markup=cancel_kb()
    )
    await state.set_state(PromoStates.waiting_for_edit_limit)
    await call.answer()

@router.message(PromoStates.waiting_for_edit_limit, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_edit_promo_limit(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    pid = data['edit_promo_id']

    try:
        limit = int(message.text)
        if limit < 0:
            raise ValueError
        
        await update_promocode_limit(pid, limit)
        await message.answer("✅ Лимит обновлен!")
        
        # Go back to details
        # We need to simulate the callback query or just send message with kb
        # Easier to just list promos or show details if we extract logic.
        # Let's show list for consistency with other edits.
        promos = await get_promocodes()
        await message.answer("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
        
    except ValueError:
        await message.answer("Ошибка: введите целое неотрицательное число.")
        return
        
    await state.clear()

@router.callback_query(F.data.startswith("promo_users_"), lambda call: call.from_user.id in ADMIN_IDS)
async def show_promo_users_details(call: types.CallbackQuery):
    pid = int(call.data.split("_")[2])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return
    
    users = await get_promocode_usage_users(promo['code'])
    if not users:
        await call.answer("Этот промокод еще никто не использовал.", show_alert=True)
        return

    text = f"<b>👥 Кто использовал промокод {promo['code']}:</b>\n\n"
    for u in users:
        username = html.escape(u['username']) if u['username'] else "Без ника"
        text += f"👤 @{username} (ID: {u['telegram_id']}) — {u['purchase_date']}\n"
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="🔙 К промокоду", callback_data=f"promo_{pid}"))
    
    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
        await call.message.answer("Конец списка.", reply_markup=builder.as_markup())
    else:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("promo_orders_"), lambda call: call.from_user.id in ADMIN_IDS)
async def show_promo_orders_details(call: types.CallbackQuery):
    pid = int(call.data.split("_")[2])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return
    
    orders = await get_promocode_usage_orders(promo['code'])
    if not orders:
        await call.answer("Покупок с этим промокодом нет.", show_alert=True)
        return

    text = f"<b>📦 Куда применили промокод {promo['code']}:</b>\n\n"
    for o in orders:
        text += f"🛒 {html.escape(o['name'])}\n   💰 Цена: {o['price']} RUB (Скидка: {o['discount_amount']} RUB)\n   📅 {o['purchase_date']}\n\n"
    
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="🔙 К промокоду", callback_data=f"promo_{pid}"))

    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
        await call.message.answer("Конец списка.", reply_markup=builder.as_markup())
    else:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("promo_preview_"), lambda call: call.from_user.id in ADMIN_IDS)
async def show_promo_preview(call: types.CallbackQuery):
    pid = int(call.data.split("_")[2])
    promo = await get_promocode_by_id(pid)
    if not promo:
        await call.answer("Промокод не найден")
        return

    products_to_check = []
    
    if promo['scope_type'] == 'promo_scope_all':
        products_to_check = await get_all_products()
    elif promo['scope_type'] == 'promo_scope_category':
        try:
            scope_ids = [int(x) for x in promo['scope_ids'].split(',') if x]
            for cid in scope_ids:
                prods = await get_products(cid)
                products_to_check.extend(prods)
        except:
            pass
    elif promo['scope_type'] == 'promo_scope_product':
        try:
            scope_ids = [int(x) for x in promo['scope_ids'].split(',') if x]
            for prid in scope_ids:
                prod = await get_product(prid)
                if prod:
                    products_to_check.append(prod)
        except:
            pass

    if not products_to_check:
        await call.answer("Нет товаров, к которым применим этот промокод.", show_alert=True)
        return

    text = f"<b>📉 Предпросмотр цен для промокода {promo['code']}:</b>\n\n"
    
    for p in products_to_check:
        p_name = p['name']
        p_price = p['price']
             
        # Apply discount logic
        price_rub = p_price
        
        if promo['discount_type'] == 'percent':
            factor = (100 - promo['value_percent']) / 100
            price_rub *= factor
        elif promo['discount_type'] == 'fixed_rub':
            price_rub = max(0, price_rub - promo['value_rub'])
        elif promo['discount_type'] == 'fixed_both':
             price_rub = max(0, price_rub - promo['value_rub'])
        
        new_price = round(price_rub, 2)
        discount_amount = round(p_price - new_price, 2)
        
        text += f"📦 {html.escape(p_name)}\n   {p_price}₽ ➡️ {new_price}₽ (Скидка: {discount_amount}₽)\n"

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="🔙 К промокоду", callback_data=f"promo_{pid}"))

    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
        await call.message.answer("Конец списка.", reply_markup=builder.as_markup())
    else:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())

@router.message(PromoStates.waiting_for_edit_value, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_edit_promo_value(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    pid = data['edit_promo_id']
    p_type = data['edit_promo_type']

    try:
        val_rub = 0.0
        val_crypto = 0.0
        val_percent = 0.0
        
        if p_type == "fixed_both":
            parts = message.text.split(":")
            val_rub = float(parts[0])
            val_crypto = float(parts[1])
        elif p_type == "percent":
            val_percent = float(message.text)
        elif p_type == "fixed_rub":
            val_rub = float(message.text)
        elif p_type == "fixed_usd":
            val_crypto = float(message.text)
            
        await update_promocode_value(pid, val_rub, val_crypto, val_percent)
        await message.answer("✅ Значение промокода обновлено!")
        
        promos = await get_promocodes()
        await message.answer("Управление промокодами.", reply_markup=admin_promocodes_kb(promos))
        
    except ValueError:
        await message.answer("Ошибка формата числа. Попробуйте еще раз.")
        return
        
    await state.clear()

# --- Statistics ---
@router.message(F.text == "📊 Статистика", lambda msg: msg.from_user.id in ADMIN_IDS)
async def show_statistics(message: types.Message):
    await message.answer("Выберите раздел статистики:", reply_markup=admin_stats_kb())

@router.callback_query(F.data == "admin_stats_menu", lambda call: call.from_user.id in ADMIN_IDS)
async def back_to_stats_menu(call: types.CallbackQuery):
    await call.message.edit_text("Выберите раздел статистики:", reply_markup=admin_stats_kb())

@router.callback_query(F.data == "stats_visitors", lambda call: call.from_user.id in ADMIN_IDS)
async def show_stats_visitors(call: types.CallbackQuery):
    now = datetime.now()
    fmt = "%Y-%m-%d %H:%M:%S"
    
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = now
    yesterday_start = today_start - timedelta(days=1)
    yesterday_end = today_start - timedelta(seconds=1)
    
    start_of_week = today_start - timedelta(days=now.weekday())
    last_week_start = start_of_week - timedelta(weeks=1)
    last_week_end = start_of_week - timedelta(seconds=1)
    
    start_of_month = today_start.replace(day=1)
    last_day_prev_month = start_of_month - timedelta(days=1)
    start_of_prev_month = last_day_prev_month.replace(day=1)
    end_of_prev_month = last_day_prev_month.replace(hour=23, minute=59, second=59)

    today_count = await get_users_count_in_range(today_start.strftime(fmt), today_end.strftime(fmt))
    yesterday_count = await get_users_count_in_range(yesterday_start.strftime(fmt), yesterday_end.strftime(fmt))
    
    week_count = await get_users_count_in_range(start_of_week.strftime(fmt), now.strftime(fmt))
    last_week_count = await get_users_count_in_range(last_week_start.strftime(fmt), last_week_end.strftime(fmt))
    
    month_count = await get_users_count_in_range(start_of_month.strftime(fmt), now.strftime(fmt))
    last_month_count = await get_users_count_in_range(start_of_prev_month.strftime(fmt), end_of_prev_month.strftime(fmt))

    def calc_change(current, previous):
        if previous == 0:
            if current == 0:
                return "0%"
            return "+100% (New)" 
        diff = current - previous
        percent = (diff / previous) * 100
        sign = "+" if percent > 0 else ""
        return f"{sign}{percent:.1f}%"

    day_change = calc_change(today_count, yesterday_count)
    week_change = calc_change(week_count, last_week_count)
    month_change = calc_change(month_count, last_month_count)
    
    text = (
        "<b>📊 Статистика посетителей (новых пользователей):</b>\n\n"
        f"<b>📅 За сегодня:</b> {today_count} ({day_change})\n"
        f"<i>Вчера: {yesterday_count}</i>\n\n"
        f"<b>🗓 За неделю:</b> {week_count} ({week_change})\n"
        f"<i>Прошлая неделя: {last_week_count}</i>\n\n"
        f"<b>📆 За месяц:</b> {month_count} ({month_change})\n"
        f"<i>Прошлый месяц: {last_month_count}</i>\n\n"
    )
    
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_stats_back_kb())

@router.callback_query(F.data == "stats_top_buyers", lambda call: call.from_user.id in ADMIN_IDS)
async def show_stats_top_buyers(call: types.CallbackQuery):
    top_buyers = await get_top_buyers()
    text = ""
    if top_buyers:
        text += "<b>🏆 Топ покупателей:</b>\n"
        for i, b in enumerate(top_buyers, 1):
            text += f"{i}. @{b['username']} (ID: {b['telegram_id']}) — {b['total_spent']}₽ ({b['order_count']} пок.)\n"
    else:
        text += "<b>🏆 Топ покупателей:</b> Пока нет покупок.\n"
        
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_stats_back_kb())

@router.callback_query(F.data == "stats_financial", lambda call: call.from_user.id in ADMIN_IDS)
async def show_stats_financial(call: types.CallbackQuery):
    fin_stats = await get_financial_stats()
    total_rev = fin_stats['total_revenue'] if fin_stats['total_revenue'] else 0.0
    total_disc = fin_stats['total_discounts'] if fin_stats['total_discounts'] else 0.0
    total_orders = fin_stats['total_orders'] if fin_stats['total_orders'] else 0
    
    text = (
        f"<b>💰 Финансы:</b>\n\n"
        f"Всего заказов: {total_orders}\n"
        f"Общая выручка: {total_rev}₽\n"
        f"Упущенная прибыль (скидки): {total_disc}₽\n"
    )
    
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_stats_back_kb())

@router.callback_query(F.data == "stats_top_promos", lambda call: call.from_user.id in ADMIN_IDS)
async def show_stats_top_promos(call: types.CallbackQuery):
    top_promos = await get_top_promocodes()
    text = ""
    if top_promos:
        text += "<b>🎫 Топ промокодов:</b>\n"
        for i, p in enumerate(top_promos, 1):
            text += f"{i}. <code>{p['promo_code']}</code> — {p['uses']} исп. (Скидка: {p['total_discount']}₽)\n"
    else:
        text += "<b>🎫 Топ промокодов:</b> Нет данных.\n"
        
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_stats_back_kb())

# --- Messaging / Broadcast ---
@router.message(F.text == "📨 Сообщения", lambda msg: msg.from_user.id in ADMIN_IDS)
async def manage_messages(message: types.Message):
    await message.answer("Выберите действие:", reply_markup=admin_messages_kb())

@router.callback_query(F.data.startswith("purchase_details_"), lambda call: call.from_user.id in ADMIN_IDS)
async def show_purchase_details(call: types.CallbackQuery):
    try:
        order_id = int(call.data.split("_")[2])
    except (IndexError, ValueError):
        await call.answer("Ошибка данных заказа.", show_alert=True)
        return
    order = await get_order_with_details(order_id)
    if not order:
        await call.answer("Заказ не найден.", show_alert=True)
        return
    username = order["username"] or "Без ника"
    price = order["price"]
    promo_code = order["promo_code"]
    discount = order["discount_amount"] if order["discount_amount"] else 0
    original_price = price + discount
    final_price = price
    product_crypto = order["product_crypto"]
    text = (
        f"<b>Новый заказ #{order['id']}</b>\n\n"
        f"👤 Пользователь: @{html.escape(username)} (ID: {order['telegram_id']})\n"
        f"📦 Товар: {html.escape(order['product_name'])}\n"
        f"💰 Сумма: {final_price}₽"
    )
    if discount:
        text += f" (до скидки {original_price}₽, скидка {discount}₽)"
    text += f"\n📅 Время: {order['purchase_date']}\n"
    if product_crypto:
        text += f"💱 Крипто: {product_crypto}\n"
    if promo_code:
        text += f"🎟 Промокод: {promo_code} (скидка {discount}₽)\n"
    else:
        text += "🎟 Промокод: не использован\n"
    await call.message.edit_text(text, parse_mode="HTML")
    await call.answer()

@router.message(F.text == "🔔 Уведомления", lambda msg: msg.from_user.id in ADMIN_IDS)
async def manage_notifications(message: types.Message):
    mode = await get_admin_notification_mode(message.from_user.id)
    if mode == "full":
        text = "Текущий режим уведомлений: Полные уведомления о покупках."
    elif mode == "brief":
        text = "Текущий режим уведомлений: Режим без спама (краткое уведомление)."
    else:
        text = "Текущий режим уведомлений: Уведомления выключены."
    await message.answer(text, reply_markup=admin_notifications_kb(mode))

@router.callback_query(F.data.in_(("admin_notif_off", "admin_notif_full", "admin_notif_brief")), lambda call: call.from_user.id in ADMIN_IDS)
async def set_notifications_mode(call: types.CallbackQuery):
    mapping = {
        "admin_notif_off": "off",
        "admin_notif_full": "full",
        "admin_notif_brief": "brief",
    }
    mode = mapping[call.data]
    await set_admin_notification_mode(call.from_user.id, mode)
    if mode == "full":
        text = "Режим уведомлений: Полные уведомления о покупках."
    elif mode == "brief":
        text = "Режим уведомлений: Режим без спама (краткое уведомление)."
    else:
        text = "Режим уведомлений: Уведомления выключены."
    await call.message.edit_text(text, reply_markup=admin_notifications_kb(mode))
    await call.answer()

@router.callback_query(F.data == "msg_broadcast", lambda call: call.from_user.id in ADMIN_IDS)
async def start_broadcast(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Отправьте сообщение (текст, фото, видео), которое нужно разослать всем пользователям:", reply_markup=cancel_kb())
    await state.set_state(AdminMessageStates.waiting_for_broadcast_msg)
    await call.answer()

@router.message(AdminMessageStates.waiting_for_broadcast_msg, lambda msg: msg.from_user.id in ADMIN_IDS)
async def receive_broadcast_msg(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    # We can copy this message later. For now, let's ask for confirmation.
    # We save message_id and chat_id (admin's chat) to copy from.
    await state.update_data(broadcast_msg_id=message.message_id, broadcast_chat_id=message.chat.id)
    
    # Send preview (copy back to admin)
    await message.answer("Вот так будет выглядеть сообщение:")
    await message.copy_to(chat_id=message.chat.id)
    await message.answer("Подтвердить рассылку?", reply_markup=admin_confirm_broadcast_kb())
    await state.set_state(AdminMessageStates.confirm_broadcast)

@router.callback_query(F.data == "confirm_broadcast_yes", AdminMessageStates.confirm_broadcast)
async def execute_broadcast(call: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    msg_id = data['broadcast_msg_id']
    from_chat_id = data['broadcast_chat_id']
    
    users = await get_all_users_list()
    count_success = 0
    count_fail = 0
    
    await call.message.edit_text("⏳ Рассылка запущена...")
    
    for u in users:
        user_id = u['telegram_id']
        try:
            await call.bot.copy_message(chat_id=user_id, from_chat_id=from_chat_id, message_id=msg_id)
            count_success += 1
        except Exception:
            # Blocked or other error
            count_fail += 1
            
    await call.message.answer(
        f"✅ Рассылка завершена!\n"
        f"Успешно: {count_success}\n"
        f"Неудачно (бот заблокирован): {count_fail}",
        reply_markup=admin_menu()
    )
    await state.clear()

@router.callback_query(F.data == "confirm_broadcast_no", AdminMessageStates.confirm_broadcast)
async def cancel_broadcast(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text("Рассылка отменена.")
    await state.clear()
    await admin_panel(call.message)

@router.callback_query(F.data == "msg_direct", lambda call: call.from_user.id in ADMIN_IDS)
async def start_direct_msg(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Введите Telegram ID пользователя, которому хотите написать:", reply_markup=cancel_kb())
    await state.set_state(AdminMessageStates.waiting_for_user_id)
    await call.answer()

@router.message(AdminMessageStates.waiting_for_user_id, lambda msg: msg.from_user.id in ADMIN_IDS)
async def receive_user_id_for_msg(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    try:
        target_id = int(message.text)
        # Optional: check if user exists in DB, but not strictly required to try sending
        await state.update_data(target_user_id=target_id)
        await message.answer(f"Введите сообщение для пользователя {target_id}:")
        await state.set_state(AdminMessageStates.waiting_for_user_msg)
    except ValueError:
        await message.answer("Некорректный ID. Введите число.")

@router.message(AdminMessageStates.waiting_for_user_msg, lambda msg: msg.from_user.id in ADMIN_IDS)
async def send_direct_msg(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    target_id = data['target_user_id']
    
    try:
        # Copy the message to the user
        await message.copy_to(chat_id=target_id)
        await message.answer(f"✅ Сообщение отправлено пользователю {target_id}!")
    except Exception as e:
        await message.answer(f"❌ Ошибка отправки: {e}")
        
    await state.clear()
    await manage_messages(message)

# --- Users Management ---
@router.message(F.text == "👥 Пользователи", lambda msg: msg.from_user.id in ADMIN_IDS)
async def manage_users(message: types.Message):
    await message.answer("Управление пользователями:", reply_markup=admin_users_kb())

@router.callback_query(F.data == "admin_users_all", lambda call: call.from_user.id in ADMIN_IDS)
async def show_all_users(call: types.CallbackQuery):
    users = await get_all_users_list()
    if not users:
        await call.answer("Нет пользователей.", show_alert=True)
        return
    
    text = "<b>Список всех пользователей:</b>\n\n"
    for u in users:
        status = "⛔" if u['is_blocked'] else "✅"
        text += f"{status} ID: <code>{u['telegram_id']}</code> | @{u['username']} | {u['joined_at']}\n"
    
    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
    else:
        await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data == "admin_users_buyers", lambda call: call.from_user.id in ADMIN_IDS)
async def show_buyers(call: types.CallbackQuery):
    users = await get_buyers_list()
    if not users:
        await call.answer("Нет покупателей.", show_alert=True)
        return
    
    text = "<b>Список покупателей:</b>\n\n"
    for u in users:
        text += f"ID: <code>{u['telegram_id']}</code> | @{u['username']}\n"
        
    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
    else:
        await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data == "admin_users_promo", lambda call: call.from_user.id in ADMIN_IDS)
async def show_promo_users(call: types.CallbackQuery):
    users = await get_promo_buyers_list()
    if not users:
        await call.answer("Нет таких пользователей.", show_alert=True)
        return
    
    text = "<b>Покупатели с промокодом:</b>\n\n"
    for u in users:
        text += f"ID: <code>{u['telegram_id']}</code> | @{u['username']} | Promo: {u['promo_code']}\n"
        
    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
    else:
        await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data == "admin_users_blocked_list", lambda call: call.from_user.id in ADMIN_IDS)
async def show_blocked_users(call: types.CallbackQuery):
    users = await get_blocked_users()
    if not users:
        await call.answer("Нет заблокированных пользователей.", show_alert=True)
        return

    text = "<b>🚫 Заблокированные пользователи:</b>\n\n"
    for u in users:
        reason = u['block_reason'] if u['block_reason'] else "Без причины"
        text += f"ID: <code>{u['telegram_id']}</code> | @{u['username']}\nПричина: {reason}\n\n"
    
    if len(text) > 4000:
        for x in range(0, len(text), 4000):
            await call.message.answer(text[x:x+4000], parse_mode="HTML")
    else:
        await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data == "admin_users_block", lambda call: call.from_user.id in ADMIN_IDS)
async def start_block_user(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Введите Telegram ID пользователя для смены статуса блокировки:", reply_markup=cancel_kb())
    await state.set_state(BlockUserStates.waiting_for_input)
    await call.answer()

@router.message(BlockUserStates.waiting_for_input, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_block_user(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return
        
    try:
        uid = int(message.text)
        current_status, _ = await get_user_block_status(uid)
        
        if current_status:
            # Currently blocked -> Unblock
            await set_user_block_status(uid, False, None)
            await message.answer(f"Пользователь {uid} разблокирован.")
            await state.clear()
            await manage_users(message)
        else:
            # Currently active -> Block (ask for reason)
            await state.update_data(block_target_id=uid)
            await message.answer(f"Введите причину блокировки для пользователя {uid}:")
            await state.set_state(BlockUserStates.waiting_for_reason)

    except ValueError:
        await message.answer("Некорректный ID.")
    except Exception as e:
        await message.answer(f"Ошибка: {e}")

@router.message(BlockUserStates.waiting_for_reason, lambda msg: msg.from_user.id in ADMIN_IDS)
async def process_block_reason(message: types.Message, state: FSMContext):
    if message.text == "🔙 В главное меню" or message.text == "❌ Отмена":
        await state.clear()
        await admin_panel(message)
        return

    data = await state.get_data()
    uid = data['block_target_id']
    reason = message.text
    
    await set_user_block_status(uid, True, reason)
    await message.answer(f"Пользователь {uid} заблокирован.\nПричина: {reason}")
    
    await state.clear()
    await manage_users(message)

# --- Stock Monitoring ---

@router.message(F.text == "📦 Количество", lambda msg: msg.from_user.id in ADMIN_IDS)
async def show_stock_monitoring(message: types.Message):
    products = await get_products_with_counts()
    waiting = await get_products_waiting_counts()
    
    # Map waiting counts by product id
    waiting_map = {w['id']: w['waiting_count'] for w in waiting}
    
    # Default sort: Ascending (count)
    sorted_products = sorted(products, key=lambda x: x['count'])
    
    text = "<b>📦 Наличие товаров:</b>\n\n"
    if not sorted_products:
        text += "Товаров пока нет."
    else:
        for p in sorted_products:
            wcnt = waiting_map.get(p['id'], 0)
            text += f"• {html.escape(p['name'])} — доступно {p['count']} | в ожидании {wcnt}\n"
        
    await message.answer(text, reply_markup=admin_stock_monitoring_kb('asc', view='stock'), parse_mode="HTML")

@router.callback_query(F.data.startswith("stock_view_"), lambda call: call.from_user.id in ADMIN_IDS)
async def stock_view_switch(call: types.CallbackQuery):
    view = call.data.split("_")[2]  # stock or wait
    if view == 'stock':
        products = await get_products_with_counts()
        waiting = await get_products_waiting_counts()
        waiting_map = {w['id']: w['waiting_count'] for w in waiting}
        sorted_products = sorted(products, key=lambda x: x['count'])
        text = "<b>📦 Наличие товаров:</b>\n\n"
        if not sorted_products:
            text += "Товаров пока нет."
        else:
            for p in sorted_products:
                wcnt = waiting_map.get(p['id'], 0)
                text += f"• {html.escape(p['name'])} — доступно {p['count']} | в ожидании {wcnt}\n"
        try:
            await call.message.edit_text(text, reply_markup=admin_stock_monitoring_kb('asc', view='stock'), parse_mode="HTML")
        except TelegramBadRequest:
            pass
    else:
        waiting = await get_products_waiting_counts()
        w_sorted = sorted(waiting, key=lambda x: x['waiting_count'])
        w_text = "<b>⏳ Количество в ожидании:</b>\n\n"
        if not w_sorted:
            w_text += "Нет подписок на уведомления."
        else:
            for w in w_sorted:
                w_text += f"• {html.escape(w['name'])} — в ожидании {w['waiting_count']}\n"
        try:
            await call.message.edit_text(w_text, reply_markup=admin_stock_monitoring_kb('asc', view='wait'), parse_mode="HTML")
        except TelegramBadRequest:
            pass
    await call.answer()

@router.callback_query(F.data.startswith("stock_sort_"), lambda call: call.from_user.id in ADMIN_IDS)
async def sort_stock_monitoring(call: types.CallbackQuery):
    _, _, view, sort_type = call.data.split("_")  # stock_sort_{view}_{asc|desc}
    
    current_sort = 'asc' if sort_type == 'asc' else 'desc'
        
    if view == 'stock':
        products = await get_products_with_counts()
        waiting = await get_products_waiting_counts()
        waiting_map = {w['id']: w['waiting_count'] for w in waiting}
        sorted_products = sorted(products, key=lambda x: x['count'], reverse=(sort_type == 'desc'))
        text = "<b>📦 Наличие товаров:</b>\n\n"
        if not sorted_products:
            text += "Товаров пока нет."
        else:
            for p in sorted_products:
                wcnt = waiting_map.get(p['id'], 0)
                text += f"• {html.escape(p['name'])} — доступно {p['count']} | в ожидании {wcnt}\n"
        try:
            await call.message.edit_text(text, reply_markup=admin_stock_monitoring_kb(current_sort, view='stock'), parse_mode="HTML")
        except TelegramBadRequest:
            pass
    else:
        waiting = await get_products_waiting_counts()
        w_sorted = sorted(waiting, key=lambda x: x['waiting_count'], reverse=(sort_type == 'desc'))
        w_text = "<b>⏳ Количество в ожидании:</b>\n\n"
        if not w_sorted:
            w_text += "Нет подписок на уведомления."
        else:
            for w in w_sorted:
                w_text += f"• {html.escape(w['name'])} — в ожидании {w['waiting_count']}\n"
        try:
            await call.message.edit_text(w_text, reply_markup=admin_stock_monitoring_kb(current_sort, view='wait'), parse_mode="HTML")
        except TelegramBadRequest:
            pass
    await call.answer()

# legacy callback removed in favor of stock_sort_ and stock_view_
