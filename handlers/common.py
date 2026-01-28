import html
from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton
from config import ADMIN_IDS
from database import register_user
from keyboards import main_menu

router = Router()

@router.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await register_user(message.from_user.id, message.from_user.username)
    
    is_admin = message.from_user.id in ADMIN_IDS
    user_name = message.from_user.first_name or "пользователь"
    
    await message.answer("🏠 Главное меню", reply_markup=main_menu(is_admin))
    
    text = (
        f"👋 Добро пожаловать, {html.escape(user_name)}.\n\n"
        "Здесь вы найдете доступы к лучшим нейросетям и сервисам. Мы автоматизировали процесс выдачи, чтобы вы экономили время и деньги.\n\n"
        "📜 <b>Важно:</b> Наш сервис работает в автоматическом режиме. Перед использованием, пожалуйста, ознакомьтесь с правилами.\n"
        "<i>Продолжая работу с ботом, вы подтверждаете, что прочитали и полностью принимаете условия "
        f'<a href="https://telegra.ph/Polzovatelskoe-soglashenie-01-28-25">Пользовательского соглашения</a> и '
        f'<a href="https://telegra.ph/Politika-konfidencialnosti-01-28-23">Политики конфиденциальности</a></i>\n\n'
        "🛒 Чтобы перейти к покупкам, откройте Каталог."
    )
    
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🛒 Каталог", callback_data="catalog"))
    
    await message.answer(
        text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
        disable_web_page_preview=True
    )

@router.message(lambda message: message.text == "🔙 В главное меню")
async def back_to_main(message: types.Message, state: FSMContext):
    await state.clear()
    is_admin = message.from_user.id in ADMIN_IDS
    await message.answer("Главное меню", reply_markup=main_menu(is_admin))
