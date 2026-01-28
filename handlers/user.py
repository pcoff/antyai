from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter
import html
from config import ADMIN_IDS
from database import (
    get_categories, get_products, get_product,
    get_available_items_count, get_user_orders, create_order,
    add_subscription_request, get_promocode,
    get_user_block_status, get_last_subscription_request_time,
    get_user, add_dispute, get_user_disputes, get_dispute,
    get_admins_with_notifications, get_last_dispute_time,
    add_stock_notification, create_ticket, get_last_ticket_time
)
from keyboards import (
    categories_kb, products_kb, product_details_kb,
    main_menu, cancel_kb, pre_checkout_kb,
    user_profile_kb, history_action_kb, select_order_for_dispute_kb,
    user_disputes_list_kb, user_dispute_details_kb, history_pagination_kb
)
from states import RequestSubscriptionState, UserCheckoutState, DisputeStates, TicketStates
from datetime import datetime, timedelta

router = Router()


# --- Blocking Middleware/Check ---
async def is_blocked_filter(message: types.Message) -> bool:
    is_blocked, _ = await get_user_block_status(message.from_user.id)
    return is_blocked

async def is_blocked_call_filter(call: types.CallbackQuery) -> bool:
    is_blocked, _ = await get_user_block_status(call.from_user.id)
    return is_blocked

@router.message(is_blocked_filter)
async def blocked_message_handler(message: types.Message):
    _, reason = await get_user_block_status(message.from_user.id)
    text = "⛔ Вы заблокированы и не можете пользоваться ботом."
    if reason:
        text += f"\nПричина: {reason}"
    await message.answer(text)

@router.callback_query(is_blocked_call_filter)
async def blocked_callback_handler(call: types.CallbackQuery):
    _, reason = await get_user_block_status(call.from_user.id)
    text = "⛔ Вы заблокированы."
    if reason:
        text += f"\nПричина: {reason}"
    await call.answer(text, show_alert=True)

# --- Handlers ---

@router.message(F.text == "📞 Связь с администрацией", StateFilter("*"))
async def create_ticket_start(message: types.Message, state: FSMContext):
    await state.clear()
    last_time_str = await get_last_ticket_time(message.from_user.id)
    if last_time_str:
        try:
            # sqlite default timestamp format: YYYY-MM-DD HH:MM:SS
            last_time = datetime.strptime(last_time_str, "%Y-%m-%d %H:%M:%S")
            diff = datetime.utcnow() - last_time
            if diff < timedelta(minutes=10):
                remaining = timedelta(minutes=10) - diff
                minutes, remainder = divmod(remaining.seconds, 60)
                await message.answer(f"⏳ Вы можете создать новый тикет через {minutes} мин. {remainder} сек.")
                return
        except ValueError:
            pass

    await message.answer(
        "Опишите вашу проблему или вопрос, и администратор ответит вам в ближайшее время:",
        reply_markup=cancel_kb()
    )
    await state.set_state(TicketStates.waiting_for_message)

@router.message(TicketStates.waiting_for_message)
async def create_ticket_finish(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu(message.from_user.id in ADMIN_IDS))
        return

    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("Ошибка: Пользователь не найден.")
        await state.clear()
        return

    await create_ticket(user['id'], message.text)
    
    await message.answer("✅ Ваш тикет создан! Администратор ответит вам в ближайшее время.", reply_markup=main_menu(message.from_user.id in ADMIN_IDS))
    
    # Notify admins
    admins = await get_admins_with_notifications()
    for admin in admins:
        try:
            await message.bot.send_message(
                admin['telegram_id'],
                f"🆕 <b>Новый тикет от @{html.escape(message.from_user.username or 'NoUsername')}</b>\n\n"
                f"{html.escape(message.text)}\n\n"
                "Перейдите в '📞 Тикеты' для ответа.",
                parse_mode="HTML"
            )
        except Exception:
            pass
            
    await state.clear()

@router.message(F.text == "🙋‍♂️ Нет нужной подписки?", StateFilter("*"))
async def request_subscription_start(message: types.Message, state: FSMContext):
    await state.clear()
    last_time_str = await get_last_subscription_request_time(message.from_user.id)
    if last_time_str:
        try:
            # sqlite default timestamp format: YYYY-MM-DD HH:MM:SS (UTC)
            last_time = datetime.strptime(last_time_str, "%Y-%m-%d %H:%M:%S")
            diff = datetime.utcnow() - last_time
            if diff < timedelta(hours=6):
                remaining = timedelta(hours=6) - diff
                hours, remainder = divmod(remaining.seconds, 3600)
                minutes, _ = divmod(remainder, 60)
                await message.answer(f"⏳ Вы можете отправить новый запрос через {hours} ч. {minutes} мин.")
                return
        except ValueError:
            # Fallback if format is different (e.g. includes timezone or T)
            pass

    await message.answer(
        "Напишите, какая подписка вам нужна, и мы постараемся её добавить:",
        reply_markup=cancel_kb()
    )
    await state.set_state(RequestSubscriptionState.waiting_for_text)



@router.message(RequestSubscriptionState.waiting_for_text)
async def request_subscription_finish(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("Отменено.", reply_markup=main_menu(message.from_user.id in ADMIN_IDS))
        return

    success = await add_subscription_request(message.from_user.id, message.text)
    if success:
        await message.answer("✅ Ваш запрос отправлен администраторам!", reply_markup=main_menu(message.from_user.id in ADMIN_IDS))
    else:
        await message.answer("❌ Ошибка при отправке запроса. Попробуйте позже.", reply_markup=main_menu(message.from_user.id in ADMIN_IDS))
    
    await state.clear()

@router.message(F.text == "🛒 Каталог", StateFilter("*"))
async def show_catalog(message: types.Message, state: FSMContext):
    await state.clear()
    categories = await get_categories()
    if not categories:
        await message.answer("Каталог пуст.")
        return
    await message.answer("Выберите категорию:", reply_markup=categories_kb(categories))

@router.callback_query(F.data == "catalog", StateFilter("*"))
async def back_to_catalog(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    categories = await get_categories()
    await call.message.edit_text("Выберите категорию:", reply_markup=categories_kb(categories))
    await call.answer()

@router.callback_query(F.data.startswith("category_"), StateFilter("*"))
async def show_products(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    parts = call.data.split("_")
    cat_id = int(parts[1])
    page = int(parts[2]) if len(parts) > 2 else 0

    products = await get_products(cat_id)
    
    if not products:
        await call.answer("В этой категории пока нет товаров.")
        return

    # Check if message is a photo (has photo attribute or caption which implies media)
    # The safest way to transition from Photo to Text is delete and send new
    if call.message.content_type == types.ContentType.PHOTO:
        await call.message.delete()
        await call.message.answer("Выберите товар:", reply_markup=products_kb(products, cat_id, page=page))
    else:
        try:
            await call.message.edit_text("Выберите товар:", reply_markup=products_kb(products, cat_id, page=page))
        except Exception:
            await call.message.delete()
            await call.message.answer("Выберите товар:", reply_markup=products_kb(products, cat_id, page=page))
    await call.answer()

@router.callback_query(F.data.startswith("product_"), StateFilter("*"))
async def show_product_details(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    prod_id = int(call.data.split("_")[1])
    product = await get_product(prod_id) # returns Row
    
    # product: id, category_id, name, description, price, image, warranty
    count = await get_available_items_count(prod_id)
    
    crypto_price = ""
    if product['price_crypto']:
        val_str = str(product['price_crypto']).strip()
        if "$" not in val_str:
             crypto_price = f" / {val_str} $"
        else:
             crypto_price = f" / {val_str}"
    
    text = (
        f"<b>{html.escape(product['name'])}</b>\n\n"
        f"{html.escape(product['description'])}\n\n"
        f"Гарантия: {html.escape(product['warranty'])}\n"
        f"💵 Цена: {product['price']}₽{crypto_price}\n"
        f"В наличии: {count} шт."
    )
    
    terms_url = product['purchase_terms_url'] if 'purchase_terms_url' in product.keys() else None
    kb = product_details_kb(prod_id, product['category_id'], terms_url, has_stock=(count > 0))
    
    if product['image']:
        if len(text) <= 1024:
            await call.message.answer_photo(product['image'], caption=text, reply_markup=kb, parse_mode="HTML")
        else:
            await call.message.answer_photo(product['image'])
            await call.message.answer(text, reply_markup=kb, parse_mode="HTML")
        await call.message.delete() # delete old menu to avoid clutter if photo is sent
    else:
        await call.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await call.answer()

@router.callback_query(F.data.startswith("notify_stock_"), StateFilter("*"))
async def subscribe_stock_notification(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        prod_id = int(call.data.split("_")[2])
    except (IndexError, ValueError):
        await call.answer("Ошибка данных.", show_alert=True)
        return
    
    success = await add_stock_notification(call.from_user.id, prod_id)
    if success:
        await call.answer("✅ Уведомлю, когда появится!", show_alert=True)
    else:
        await call.answer("Вы уже подписаны на уведомление.", show_alert=True)

@router.callback_query(F.data.startswith("buy_"), StateFilter("*"))
async def open_pre_checkout(call: types.CallbackQuery, state: FSMContext):
    # Clear any previous promo state to prevent cross-product contamination
    await state.clear()
    
    prod_id = int(call.data.split("_")[1])
    product = await get_product(prod_id)
    if not product:
        await call.answer("Товар не найден.", show_alert=True)
        return

    count = await get_available_items_count(prod_id)
    if count == 0:
        await call.answer("Товар закончился!", show_alert=True)
        return
        
    price_rub = product['price']
    price_crypto = product['price_crypto']
    
    await call.message.edit_reply_markup(reply_markup=pre_checkout_kb(prod_id, price_rub, price_crypto))
    await call.answer()

@router.callback_query(F.data.startswith("apply_promo_"))
async def apply_promo_start(call: types.CallbackQuery, state: FSMContext):
    prod_id = int(call.data.split("_")[2])
    await state.update_data(promo_product_id=prod_id)
    await state.set_state(UserCheckoutState.waiting_for_promo)
    await call.message.answer("Введите промокод:", reply_markup=cancel_kb())
    await call.answer()

@router.message(UserCheckoutState.waiting_for_promo)
async def process_promo_code(message: types.Message, state: FSMContext):
    if message.text in ["❌ Отмена", "🔙 В главное меню"]:
        await state.clear()
        await message.answer("Ввод промокода отменен.", reply_markup=main_menu(message.from_user.id in ADMIN_IDS))
        return

    code = message.text.strip().upper()
    promo = await get_promocode(code)
    
    if not promo:
        await message.answer("❌ Промокод не найден. Попробуйте еще раз или нажмите Отмена.")
        return

    data = await state.get_data()
    prod_id = data.get("promo_product_id")
    if not prod_id:
        await message.answer("Ошибка контекста. Начните заново.")
        await state.clear()
        return

    product = await get_product(prod_id)
    if not product:
        await message.answer("Товар не найден.")
        await state.clear()
        return

    # Validate Scope
    is_valid_scope = False
    if promo['scope_type'] == 'promo_scope_all':
        is_valid_scope = True
    elif promo['scope_type'] == 'promo_scope_category':
        scope_ids_str = promo['scope_ids'] or ""
        scope_ids = [int(x) for x in scope_ids_str.split(',') if x]
        if product['category_id'] in scope_ids:
            is_valid_scope = True
    elif promo['scope_type'] == 'promo_scope_product':
        scope_ids_str = promo['scope_ids'] or ""
        scope_ids = [int(x) for x in scope_ids_str.split(',') if x]
        if product['id'] in scope_ids:
            is_valid_scope = True
            
    if not is_valid_scope:
        await message.answer("❌ Этот промокод не применим к данному товару.")
        return

    # Check Limit
    if promo['max_uses'] > 0 and promo['current_uses'] >= promo['max_uses']:
        await message.answer("❌ Этот промокод больше не действителен (лимит исчерпан).")
        return

    # Calculate Price
    price_rub = product['price']
    price_crypto_str = product['price_crypto']
    
    original_price_rub = price_rub
    
    # Parse crypto price if exists
    price_crypto = 0.0
    crypto_suffix = ""
    if price_crypto_str:
        import re
        match = re.match(r"([\d\.]+)(.*)", price_crypto_str)
        if match:
            try:
                price_crypto = float(match.group(1))
                crypto_suffix = match.group(2)
            except:
                pass

    # Apply Discount
    if promo['discount_type'] == 'percent':
        factor = (100 - promo['value_percent']) / 100
        price_rub *= factor
        if price_crypto > 0:
            price_crypto *= factor
            
    elif promo['discount_type'] == 'fixed_rub':
        price_rub = max(0, price_rub - promo['value_rub'])
        
    elif promo['discount_type'] == 'fixed_usd':
        if price_crypto > 0:
            price_crypto = max(0, price_crypto - promo['value_crypto'])
            
    elif promo['discount_type'] == 'fixed_both':
        price_rub = max(0, price_rub - promo['value_rub'])
        if price_crypto > 0:
            price_crypto = max(0, price_crypto - promo['value_crypto'])

    discount_amount = original_price_rub - price_rub

    # Format back
    new_price_rub = round(price_rub, 2)
    new_price_crypto = None
    if price_crypto_str:
        suffix = crypto_suffix if crypto_suffix else "$"
        if price_crypto > 0:
            new_price_crypto = f"{round(price_crypto, 2)}{suffix}"
        else:
            new_price_crypto = f"0{suffix}"

    await state.update_data(applied_promo_code=code, final_price_rub=new_price_rub, discount_amount=discount_amount)
    
    await message.answer(f"✅ Промокод {code} применен!")
    
    await message.answer(
        f"Цена с учетом скидки:\nRUB: {new_price_rub}₽" + (f"\nCrypto: {new_price_crypto}$" if new_price_crypto else ""),
        reply_markup=pre_checkout_kb(prod_id, new_price_rub, new_price_crypto, promo_applied=True)
    )
    await state.set_state(None)

@router.callback_query(F.data.startswith("confirm_buy_"))
async def confirm_buy_product(call: types.CallbackQuery, state: FSMContext):
    prod_id = int(call.data.split("_")[2])
    
    count = await get_available_items_count(prod_id)
    if count == 0:
        await call.answer("Товар закончился!", show_alert=True)
        return

    data = await state.get_data()
    promo_code = data.get('applied_promo_code')
    # Use final price if promo applied, else fetch original price
    # But wait, the button callback data usually encodes price in simple bots, 
    # but here we rely on state or DB.
    # If user didn't apply promo, final_price_rub might be missing or old.
    # Safe to re-fetch product price if no promo.
    
    product = await get_product(prod_id)
    price = product['price']
    discount = 0.0
    
    if promo_code and data.get('final_price_rub') is not None:
        price = data['final_price_rub']
        discount = data.get('discount_amount', 0.0)
    
    # Mock Payment Logic (Since user didn't provide payment provider)
    # We proceed directly to create_order
    
    # Get internal user ID
    user_info = await get_user(call.from_user.id)
    if not user_info:
        await call.answer("Ошибка пользователя.", show_alert=True)
        return
    internal_user_id = user_info['id']

    try:
        order_id, item_data = await create_order(
            user_id=internal_user_id,
            product_id=prod_id,
            price=price,
            promo_code=promo_code,
            discount_amount=discount
        )
    except ValueError as e:
        if str(e) == "Promocode limit reached":
             await call.answer("Ошибка: лимит промокода исчерпан.", show_alert=True)
        else:
             await call.answer("Произошла ошибка при оформлении заказа.", show_alert=True)
        return
    except Exception as e:
        print(f"Order Error: {e}")
        await call.answer("Произошла ошибка при оформлении заказа. Попробуйте позже или обратитесь в поддержку.", show_alert=True)
        return

    if item_data:
        promo_info = ""
        if promo_code:
            promo_info = f"\n🎟 Промокод: {promo_code} (-{discount}₽)"
        await call.message.delete()
        await call.message.answer(
            f"✅ Оплата прошла успешно!\n\n"
            f"📦 Ваш товар:\n{item_data}\n"
            f"{promo_info}\n"
            f"💰 Итого оплачено: {price}₽\n\n"
            f"Спасибо за покупку!",
            reply_markup=main_menu()
        )
        await state.clear()
        admins = await get_admins_with_notifications()
        if admins:
            original_price = price + discount
            price_line = f"💰 Сумма: {price}₽"
            if discount:
                price_line += f" (до скидки {original_price}₽, скидка {discount}₽)"
            product_crypto = product["price_crypto"]
            text_full = (
                "Новый заказ\n\n"
                f"👤 Пользователь: @{html.escape(user_info['username']) if user_info['username'] else 'Без ника'} (ID: {call.from_user.id})\n"
                f"📦 Товар: {html.escape(product['name'])}\n"
                f"{price_line}\n"
                f"📅 Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            )
            if product_crypto:
                text_full += f"💱 Крипто: {product_crypto}\n"
            if promo_code:
                text_full += f"🎟 Промокод: {promo_code} (скидка {discount}₽)\n"
            else:
                text_full += "🎟 Промокод: не использован\n"
            for row in admins:
                admin_id = row["admin_id"]
                mode = row["mode"]
                if mode == "full":
                    await call.bot.send_message(admin_id, text_full, parse_mode="HTML")
                elif mode == "brief":
                    kb = types.InlineKeyboardMarkup(
                        inline_keyboard=[
                            [
                                types.InlineKeyboardButton(
                                    text="Подробнее",
                                    callback_data=f"purchase_details_{order_id}"
                                )
                            ]
                        ]
                    )
                    await call.bot.send_message(admin_id, "Кто-то совершил покупку.", reply_markup=kb)
    else:
         await call.answer("Ошибка: товар закончился или сбой.", show_alert=True)

@router.message(F.text == "👤 Личный кабинет", StateFilter("*"))
async def user_profile(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Личный кабинет:", reply_markup=user_profile_kb())

@router.message(F.text == "📄 Условия использования", StateFilter("*"))
async def show_terms(message: types.Message, state: FSMContext):
    await state.clear()
    terms_text = (
        "<b>📄 Условия использования</b>\n\n"
        '<a href="https://telegra.ph/Politika-konfidencialnosti-01-28-23">Политика конфиденциальности</a>\n'
        '<a href="https://telegra.ph/Polzovatelskoe-soglashenie-01-28-25">Пользовательское соглашение</a>'
    )
    await message.answer(terms_text, parse_mode="HTML", disable_web_page_preview=True)

@router.message(F.text == "⚖️ Мои споры", StateFilter("*"))
async def my_disputes(message: types.Message, state: FSMContext):
    await state.clear()
    user_info = await get_user(message.from_user.id)
    if not user_info:
        await message.answer("Ошибка доступа.")
        return
        
    disputes = await get_user_disputes(user_info['id'])
    if not disputes:
        await message.answer("У вас нет открытых или завершенных споров.")
        return
        
    await message.answer(
        "<b>⚖️ Ваши споры:</b>\nВыберите спор для просмотра деталей:",
        parse_mode="HTML",
        reply_markup=user_disputes_list_kb(disputes)
    )

@router.callback_query(F.data == "back_to_user_disputes", StateFilter("*"))
async def back_to_user_disputes_cb(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    user_info = await get_user(call.from_user.id)
    if not user_info:
        await call.answer("Ошибка доступа.")
        return
    
    disputes = await get_user_disputes(user_info['id'])
    await call.message.edit_text(
        "<b>⚖️ Ваши споры:</b>\nВыберите спор для просмотра деталей:",
        parse_mode="HTML",
        reply_markup=user_disputes_list_kb(disputes)
    )
    await call.answer()

@router.callback_query(F.data.startswith("user_dispute_"), StateFilter("*"))
async def show_user_dispute_details(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        did = int(call.data.split("_")[2])
        dispute = await get_dispute(did)
        if not dispute:
            await call.answer("Спор не найден.", show_alert=True)
            return
        
        # Security check: ensure the dispute belongs to the user
        if str(dispute['telegram_id']) != str(call.from_user.id):
             await call.answer("Это не ваш спор.", show_alert=True)
             return

        status_text = "⏳ Ожидание" if dispute['status'] == 'open' else "✅ Закрыт"
        
        # Format date
        try:
            dt = datetime.strptime(dispute['created_at'], "%Y-%m-%d %H:%M:%S")
            formatted_date = dt.strftime("%d.%m.%Y %H:%M")
        except ValueError:
            formatted_date = dispute['created_at']

        text = (
            f"<b>🔴 Спор #{dispute['id']}</b>\n"
            f"📦 Заказ: {html.escape(dispute['product_name'])}\n"
            f"❓ <b>Причина:</b>\n{html.escape(dispute['reason'])}\n\n"
        )
        
        if dispute['admin_reply']:
            text += (
                f"👮 <b>Ответ администратора:</b>\n"
                f"{html.escape(dispute['admin_reply'])}\n\n"
            )
        else:
            text += "👮 <b>Ответ администратора:</b>\nОжидайте ответа...\n\n"
            
        text += (
            f"📌 Статус: {status_text}\n"
            f"📅 Дата: {formatted_date}\n"
            f"-------------------------"
        )
        
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=user_dispute_details_kb())
        await call.answer()
    except Exception as e:
        await call.answer(f"Ошибка: {e}", show_alert=True)

async def show_history_page(message_or_call, page=0):
    user_id = message_or_call.from_user.id
    user_info = await get_user(user_id)
    if not user_info:
        orders = []
    else:
        orders = await get_user_orders(user_info['id'])

    if not orders:
        text = "У вас пока нет покупок."
        if isinstance(message_or_call, types.CallbackQuery):
             await message_or_call.answer(text, show_alert=True)
        else:
             await message_or_call.answer(text)
        return
    
    page_size = 5
    total_pages = (len(orders) + page_size - 1) // page_size
    
    if page < 0: page = 0
    if page >= total_pages: page = total_pages - 1
    
    start = page * page_size
    end = start + page_size
    current_orders = orders[start:end]
    
    text = f"<b>Ваши покупки (Страница {page+1} из {total_pages}):</b>\n\n"
    for order in current_orders:
        price_text = f"{order['price']}₽"
        promo_text = ""
        if order['promo_code']:
            disc = order['discount_amount'] if order['discount_amount'] else 0
            original_price = order['price'] + disc
            price_text = f"{order['price']}₽ (<s>{original_price}₽</s>)"
            promo_text = f"🎟 Промокод: {order['promo_code']} (-{disc}₽)\n"
        
        prod_name = order['name'] if order['name'] else "Товар удален"
        item_data = order['data'] if order['data'] else "Данные недоступны"

        text += (
            f"📦 <b>{html.escape(prod_name)}</b>\n"
            f"📅 {order['purchase_date']}\n"
            f"💰 {price_text}\n"
            f"{promo_text}"
            f"📄 Данные:\n<code>{html.escape(item_data)}</code>\n"
            f"-------------------------\n"
        )
    
    kb = history_pagination_kb(page, total_pages)
    
    if isinstance(message_or_call, types.CallbackQuery):
        await message_or_call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
        await message_or_call.answer()
    else:
        await message_or_call.answer(text, parse_mode="HTML", reply_markup=kb)

@router.message(F.text == "📜 История покупок", StateFilter("*"))
async def show_history(message: types.Message, state: FSMContext):
    await state.clear()
    await show_history_page(message, 0)

@router.callback_query(F.data.startswith("history_page_"), StateFilter("*"))
async def history_pagination_handler(call: types.CallbackQuery, state: FSMContext):
    page = int(call.data.split("_")[2])
    await show_history_page(call, page)

@router.callback_query(F.data == "open_dispute_select", StateFilter("*"))
async def start_open_dispute(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    
    last_time_str = await get_last_dispute_time(call.from_user.id)
    if last_time_str:
        try:
            last_time = datetime.strptime(last_time_str, "%Y-%m-%d %H:%M:%S")
            diff = datetime.utcnow() - last_time
            if diff < timedelta(minutes=30):
                remaining = timedelta(minutes=30) - diff
                minutes, _ = divmod(remaining.seconds, 60)
                await call.answer(f"⏳ Новый спор можно открыть через {minutes} мин.", show_alert=True)
                return
        except ValueError:
            pass

    user_info = await get_user(call.from_user.id)
    if not user_info:
        await call.answer("Ошибка пользователя")
        return

    orders = await get_user_orders(user_info['id'])
    if not orders:
        await call.answer("Нет покупок для спора.", show_alert=True)
        return
    
    # Show last 10 orders to pick from
    recent_orders = orders[:10]
    await call.message.edit_text(
        "Выберите заказ, по которому хотите открыть спор:", 
        reply_markup=select_order_for_dispute_kb(recent_orders)
    )
    await call.answer()

@router.callback_query(F.data == "profile_back", StateFilter("*"))
async def back_to_profile(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.delete()
    await call.message.answer("Личный кабинет:", reply_markup=user_profile_kb())
    await call.answer()

@router.callback_query(F.data.startswith("dispute_order_"), StateFilter("*"))
async def input_dispute_reason(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    order_id = int(call.data.split("_")[2])
    await state.update_data(dispute_order_id=order_id)
    
    await call.message.delete()
    await call.message.answer(
        "Опишите проблему максимально подробно. Ваше сообщение будет отправлено администратору:",
        reply_markup=cancel_kb()
    )
    await state.set_state(DisputeStates.waiting_for_reason)
    await call.answer()

@router.message(DisputeStates.waiting_for_reason)
async def process_dispute_reason(message: types.Message, state: FSMContext):
    if message.text == "❌ Отмена" or message.text == "🔙 В главное меню":
        await state.clear()
        await message.answer("Создание спора отменено.", reply_markup=user_profile_kb())
        return

    data = await state.get_data()
    order_id = data.get("dispute_order_id")
    
    user_info = await get_user(message.from_user.id)
    
    if not user_info:
         await message.answer("Ошибка авторизации.")
         await state.clear()
         return

    await add_dispute(user_info['id'], order_id, message.text)
    
    await message.answer("✅ Спор открыт! Администратор рассмотрит вашу заявку и ответит в ближайшее время.", reply_markup=user_profile_kb())
    await state.clear()
