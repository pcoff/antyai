from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def main_menu(is_admin=False):
    if is_admin:
        kb = [
            [KeyboardButton(text="➕ Категории"), KeyboardButton(text="📦 Товары")],
            [KeyboardButton(text="📥 Загрузить товар"), KeyboardButton(text="📋 Запросы")],
            [KeyboardButton(text="🎟 Промокоды"), KeyboardButton(text="👥 Пользователи")],
            [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="📨 Сообщения")],
            [KeyboardButton(text="⚖️ Споры"), KeyboardButton(text="📞 Тикеты")],
            [KeyboardButton(text="📦 Количество"), KeyboardButton(text="🔔 Уведомления")]
        ]
    else:
        kb = [
            [KeyboardButton(text="🛒 Каталог"), KeyboardButton(text="👤 Личный кабинет")],
            [KeyboardButton(text="🙋‍♂️ Нет нужной подписки?"), KeyboardButton(text="📞 Связь с администрацией")]
        ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def user_profile_kb():
    kb = [
        [KeyboardButton(text="📜 История покупок"), KeyboardButton(text="⚖️ Мои споры")],
        [KeyboardButton(text="📄 Условия использования")],
        [KeyboardButton(text="🔙 В главное меню")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def admin_menu():
    return main_menu(is_admin=True)

def history_action_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="⚠️ Сообщить о проблеме", callback_data="open_dispute_select")
    builder.adjust(1)
    return builder.as_markup()

def history_pagination_kb(page, total_pages):
    builder = InlineKeyboardBuilder()
    buttons = []
    if page > 0:
        buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"history_page_{page-1}"))
    if page < total_pages - 1:
        buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"history_page_{page+1}"))
    
    if buttons:
        builder.row(*buttons)
    
    # Always show "Report problem" button
    builder.row(InlineKeyboardButton(text="⚠️ Сообщить о проблеме", callback_data="open_dispute_select"))
    
    return builder.as_markup()

def select_order_for_dispute_kb(orders):
    builder = InlineKeyboardBuilder()
    for o in orders:
        # o: id, name, price, date
        date_str = o['purchase_date'].split()[0]
        builder.button(text=f"{o['name']} ({date_str})", callback_data=f"dispute_order_{o['id']}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="profile_back"))
    return builder.as_markup()

def admin_disputes_list_kb(disputes):
    builder = InlineKeyboardBuilder()
    if not disputes:
        builder.button(text="Нет активных споров", callback_data="noop")
    else:
        for d in disputes:
            # d: id, user_id, username, product_name, date
            builder.button(text=f"🔴 {d['username']} | {d['product_name']}", callback_data=f"adm_dispute_{d['id']}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_dispute_actions_kb(dispute_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✍️ Ответить и закрыть", callback_data=f"adm_reply_dispute_{dispute_id}")
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_disputes_list"))
    return builder.as_markup()


def user_disputes_list_kb(disputes):
    builder = InlineKeyboardBuilder()
    if not disputes:
        builder.button(text="Нет споров", callback_data="noop")
    else:
        for d in disputes:
            status_icon = "⏳" if d['status'] == 'open' else "✅"
            # Show product name if available, otherwise just ID
            # sqlite3.Row does not support .get(), access by key or index
            try:
                prod_name = d['product_name']
            except (IndexError, KeyError):
                prod_name = '???'
            
            builder.button(text=f"{status_icon} Спор #{d['id']} ({prod_name})", callback_data=f"user_dispute_{d['id']}")
    builder.adjust(1)
    # No back button needed as it's a message response to a menu button, 
    # but we might want one if we entered via callback. 
    # Actually, usually "My Disputes" is a fresh message.
    return builder.as_markup()

def admin_tickets_list_kb(tickets):
    builder = InlineKeyboardBuilder()
    if not tickets:
        builder.button(text="Нет активных тикетов", callback_data="noop")
    else:
        for t in tickets:
            # t: id, user_id, username, message, status, created_at
            builder.button(text=f"📨 {t['username']} | #{t['id']}", callback_data=f"adm_ticket_{t['id']}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_ticket_actions_kb(ticket_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✍️ Ответить и закрыть", callback_data=f"adm_reply_ticket_{ticket_id}")
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_tickets_list"))
    return builder.as_markup()

def user_dispute_details_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_user_disputes"))
    return builder.as_markup()


def admin_messages_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="📢 Рассылка всем", callback_data="msg_broadcast")
    builder.button(text="👤 Личное сообщение", callback_data="msg_direct")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_notifications_kb(current_mode):
    builder = InlineKeyboardBuilder()
    off_text = "🔕 Выкл" if current_mode != "off" else "✅ 🔕 Выкл"
    full_text = "📃 Полные" if current_mode != "full" else "✅ 📃 Полные"
    brief_text = "🚫 Без спама" if current_mode != "brief" else "✅ 🚫 Без спама"
    builder.button(text=off_text, callback_data="admin_notif_off")
    builder.button(text=full_text, callback_data="admin_notif_full")
    builder.button(text=brief_text, callback_data="admin_notif_brief")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_stock_monitoring_kb(current_sort='asc', view='stock'):
    builder = InlineKeyboardBuilder()
    stock_text = "✅ 📦 В наличии" if view == 'stock' else "📦 В наличии"
    wait_text = "✅ ⏳ В ожидании" if view == 'wait' else "⏳ В ожидании"
    asc_text = "✅ ⬆️ По возрастанию" if current_sort == 'asc' else "⬆️ По возрастанию"
    desc_text = "✅ ⬇️ По убыванию" if current_sort == 'desc' else "⬇️ По убыванию"
    
    builder.row(
        InlineKeyboardButton(text=stock_text, callback_data="stock_view_stock"),
        InlineKeyboardButton(text=wait_text, callback_data="stock_view_wait")
    )
    builder.row(
        InlineKeyboardButton(text=asc_text, callback_data=f"stock_sort_{view}_asc"),
        InlineKeyboardButton(text=desc_text, callback_data=f"stock_sort_{view}_desc")
    )
    
    return builder.as_markup()

def admin_confirm_broadcast_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data="confirm_broadcast_yes")
    builder.button(text="❌ Отмена", callback_data="confirm_broadcast_no")
    builder.adjust(2)
    return builder.as_markup()

def admin_users_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="Все пользователи", callback_data="admin_users_all")
    builder.button(text="Покупатели", callback_data="admin_users_buyers")
    builder.button(text="С промокодом", callback_data="admin_users_promo")
    builder.button(text="🚫 Забаненные", callback_data="admin_users_blocked_list")
    builder.button(text="Бан/Разбан", callback_data="admin_users_block")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="🔙 В главное меню")]], resize_keyboard=True)

def pre_checkout_kb(product_id, price_rub, price_crypto=None, promo_applied=False):
    builder = InlineKeyboardBuilder()
    price_text = f"{price_rub}₽"
    if price_crypto:
        price_text += f" / {price_crypto}$"
    
    builder.button(text=f"✅ Купить (Тест)", callback_data=f"confirm_buy_{product_id}")
    
    if not promo_applied:
        builder.button(text="🎟 Промокод", callback_data=f"apply_promo_{product_id}")
        
    builder.button(text="🔙 Назад", callback_data=f"product_{product_id}")
    builder.adjust(1)
    return builder.as_markup()

def categories_kb(categories):
    builder = InlineKeyboardBuilder()
    for cat_id, name in categories:
        builder.button(text=name, callback_data=f"category_{cat_id}")
    builder.adjust(2)
    # Back button removed as per user request (top level menu)
    return builder.as_markup()

def products_kb(products, category_id, page=0, page_size=10):
    builder = InlineKeyboardBuilder()
    
    start_index = page * page_size
    end_index = start_index + page_size
    current_products = products[start_index:end_index]
    
    for prod_id, name, price in current_products:
        builder.button(text=f"{name} | {price}₽", callback_data=f"product_{prod_id}")
    builder.adjust(1)
    
    # Navigation
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"category_{category_id}_{page-1}"))
    if end_index < len(products):
        nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"category_{category_id}_{page+1}"))
        
    if nav_buttons:
        builder.row(*nav_buttons)

    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="catalog"))
    return builder.as_markup()

def product_details_kb(product_id, category_id, terms_url=None, has_stock=True):
    builder = InlineKeyboardBuilder()
    if has_stock:
        builder.button(text="💳 Купить", callback_data=f"buy_{product_id}")
    else:
        builder.button(text="🔔 Уведомить о наличии", callback_data=f"notify_stock_{product_id}")
    if terms_url:
        builder.button(text="📄 Условия покупки", url=terms_url)
    builder.button(text="🔙 Назад", callback_data=f"category_{category_id}")
    builder.adjust(1)
    return builder.as_markup()

def product_open_kb(product_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="🛒 Открыть товар", callback_data=f"product_{product_id}")
    builder.adjust(1)
    return builder.as_markup()

# Admin inline keyboards
def admin_categories_kb(categories):
    builder = InlineKeyboardBuilder()
    for cat_id, name in categories:
        builder.button(text=f"❌ {name}", callback_data=f"del_category_{cat_id}")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="➕ Добавить категорию", callback_data="add_category"))
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_products_select_cat_kb(categories, action_prefix="select_cat_prod"):
    builder = InlineKeyboardBuilder()
    for cat_id, name in categories:
        builder.button(text=name, callback_data=f"{action_prefix}_{cat_id}")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_products_kb(products):
    builder = InlineKeyboardBuilder()
    for prod_id, name, _ in products:
        builder.button(text=f"📦 {name}", callback_data=f"open_prod_{prod_id}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="➕ Добавить товар", callback_data="add_product"))
    return builder.as_markup()

def admin_product_manage_kb(product_id, category_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Изм. Название", callback_data=f"edit_prod_name_{product_id}")
    builder.button(text="✏️ Изм. Описание", callback_data=f"edit_prod_desc_{product_id}")
    builder.button(text="✏️ Изм. Цену (RUB)", callback_data=f"edit_prod_price_{product_id}")
    builder.button(text="✏️ Изм. Цену (Crypto)", callback_data=f"edit_prod_crypto_{product_id}")
    builder.button(text="🖼 Изм. Фото", callback_data=f"edit_prod_image_{product_id}")
    builder.button(text="🛡 Изм. Гарантию", callback_data=f"edit_prod_warranty_{product_id}")
    builder.button(text="📄 Изм. Условия", callback_data=f"edit_prod_terms_{product_id}")
    builder.button(text="❌ Удалить товар", callback_data=f"del_product_{product_id}")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data=f"select_cat_prod_{category_id}"))
    return builder.as_markup()

def admin_promocodes_kb(promocodes):
    builder = InlineKeyboardBuilder()
    # Limit to 50
    for pc_id, code, _ in promocodes[:50]:
        builder.button(text=f"{code}", callback_data=f"promo_{pc_id}")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="➕ Добавить промокод", callback_data="add_promo"))
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_promo_details_kb(promo_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Изменить значение", callback_data=f"edit_promo_val_{promo_id}")
    builder.button(text="✏️ Изменить тип", callback_data=f"edit_promo_type_{promo_id}")
    builder.button(text="✏️ Изменить область", callback_data=f"edit_promo_scope_{promo_id}")
    builder.button(text="✏️ Изменить лимит", callback_data=f"edit_promo_limit_{promo_id}")
    builder.button(text="📉 Предпросмотр цен", callback_data=f"promo_preview_{promo_id}")
    builder.button(text="👥 Кто использовал", callback_data=f"promo_users_{promo_id}")
    builder.button(text="📦 Куда применили", callback_data=f"promo_orders_{promo_id}")
    builder.button(text="🗑 Удалить", callback_data=f"del_promo_{promo_id}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 К списку", callback_data="admin_promocodes_list"))
    return builder.as_markup()

def admin_promo_type_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="Процент (%)", callback_data="promo_type_percent")
    builder.button(text="Сумма (RUB)", callback_data="promo_type_fixed_rub")
    builder.button(text="Сумма (Crypto)", callback_data="promo_type_fixed_usd")
    builder.button(text="Сумма (RUB + Crypto)", callback_data="promo_type_fixed_both")
    builder.adjust(1)
    return builder.as_markup()

def admin_promo_scope_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="Все товары", callback_data="promo_scope_all")
    builder.button(text="Категория", callback_data="promo_scope_category")
    builder.button(text="Товар", callback_data="promo_scope_product")
    builder.adjust(1)
    return builder.as_markup()

def admin_stats_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="👥 Посетители", callback_data="stats_visitors")
    builder.button(text="🏆 Топ покупателей", callback_data="stats_top_buyers")
    builder.button(text="💰 Финансы", callback_data="stats_financial")
    builder.button(text="🎫 Топ промокодов", callback_data="stats_top_promos")
    builder.adjust(2)
    builder.row(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_home"))
    return builder.as_markup()

def admin_stats_back_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔙 К статистике", callback_data="admin_stats_menu"))
    return builder.as_markup()
