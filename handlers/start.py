from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from keyboards.language_keyboard import language_keyboard
from services.analytics_service import log_event
from services.user_service import upsert_user

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = await upsert_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user.get('user_id'), 'bot_started')

    await message.answer(
        'Здравствуйте! Этот бот помогает узнать о городских инициативах Алматы, выбрать район и оставить свое мнение.\n\n'
        'Выберите язык / Тілді таңдаңыз:',
        reply_markup=language_keyboard(),
    )
