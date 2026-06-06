from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from keyboards.menu_keyboard import main_menu_keyboard
from services.analytics_service import log_event
from services.user_service import require_user

router = Router()


@router.callback_query(F.data == 'main_menu')
async def main_menu_callback(callback: CallbackQuery) -> None:
    user = await require_user(callback.from_user.id, callback.from_user.username)
    if user:
        await log_event(user['user_id'], 'menu_opened')
    await callback.message.answer('Главное меню:', reply_markup=main_menu_keyboard())
    await callback.answer()


@router.message(F.text == 'Помощь')
async def help_message(message: Message) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user['user_id'], 'help_opened')
    await message.answer(
        'Этот бот помогает выбрать район Алматы, посмотреть городские инициативы и оставить мнение или предложение.\n\n'
        'Начните с кнопки “Посмотреть инициативы”.',
        reply_markup=main_menu_keyboard(),
    )
