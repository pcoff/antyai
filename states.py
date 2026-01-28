from aiogram.fsm.state import State, StatesGroup

class CategoryStates(StatesGroup):
    waiting_for_name = State()

class ProductStates(StatesGroup):
    waiting_for_category = State()
    waiting_for_name = State()
    waiting_for_description = State()
    waiting_for_price = State()
    waiting_for_price_crypto = State()
    waiting_for_image = State()
    waiting_for_warranty = State()
    waiting_for_terms_url = State()

class ProductEditStates(StatesGroup):
    waiting_for_new_name = State()
    waiting_for_new_description = State()
    waiting_for_new_price = State()
    waiting_for_new_crypto = State()
    waiting_for_new_image = State()
    waiting_for_new_warranty = State()
    waiting_for_new_terms_url = State()

class StockStates(StatesGroup):
    waiting_for_product = State()
    waiting_for_data = State()

class RequestSubscriptionState(StatesGroup):
    waiting_for_text = State()

class PromoStates(StatesGroup):
    waiting_for_code = State()
    waiting_for_type = State()
    waiting_for_value = State()
    waiting_for_scope_type = State()
    waiting_for_scope_id = State()
    waiting_for_edit_value = State()
    waiting_for_edit_limit = State()

class UserCheckoutState(StatesGroup):
    waiting_for_promo = State()

class BlockUserStates(StatesGroup):
    waiting_for_input = State()
    waiting_for_reason = State()

class AdminMessageStates(StatesGroup):
    waiting_for_message = State()
    waiting_for_user_id = State()
    waiting_for_user_msg = State()
    waiting_for_broadcast_msg = State()
    confirm_broadcast = State()

class DisputeStates(StatesGroup):
    waiting_for_reason = State()

class AdminDisputeStates(StatesGroup):
    waiting_for_reply = State()
    waiting_for_broadcast_msg = State()
    confirm_broadcast = State()

class TicketStates(StatesGroup):
    waiting_for_message = State()

class AdminTicketStates(StatesGroup):
    waiting_for_reply = State()
