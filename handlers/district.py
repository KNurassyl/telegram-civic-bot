from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from keyboards.district_keyboard import DISTRICTS, district_keyboard
from keyboards.menu_keyboard import main_menu_keyboard
from services.analytics_service import log_event
from services.nudge_service import get_nudge
from services.user_service import require_user, update_district

router = Router()


@router.message(F.text == 'Изменить район')
async def change_district(message: Message) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user['user_id'], 'district_change_started')
    await message.answer('Выберите новый район:', reply_markup=district_keyboard(prefix='district_change'))


@router.callback_query(F.data.startswith('district:') | F.data.startswith('district_change:'))
async def choose_district(callback: CallbackQuery) -> None:
    prefix, raw_id = callback.data.split(':', 1)
    district_id = int(raw_id)
    user = await require_user(callback.from_user.id, callback.from_user.username)
    if not user:
        await callback.message.answer('Не удалось найти пользователя. Попробуйте /start.')
        await callback.answer()
        return

    await update_district(user['user_id'], district_id)
    event_type = 'district_changed' if prefix == 'district_change' else 'district_selected'
    await log_event(user['user_id'], event_type, metadata={'district_id': district_id})

    language = user.get('language', 'ru')
    text, _ = await get_nudge('personalization', language=language, user_id=user['user_id'])
    district_name = dict(DISTRICTS).get(district_id, 'выбранный район')
    await callback.message.answer(
        f'Район: {district_name}\n\n{text}',
        reply_markup=main_menu_keyboard(),
    )
    await log_event(user['user_id'], 'menu_opened')
    await callback.answer()
