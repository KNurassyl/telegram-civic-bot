from aiogram import F, Router
from aiogram.types import CallbackQuery

from keyboards.district_keyboard import district_keyboard
from services.analytics_service import log_event
from services.user_service import require_user, update_language

router = Router()


@router.callback_query(F.data.startswith('lang:'))
async def choose_language(callback: CallbackQuery) -> None:
    language = callback.data.split(':', 1)[1]
    user = await require_user(callback.from_user.id, callback.from_user.username)
    if not user:
        await callback.message.answer('Не удалось создать пользователя. Попробуйте /start еще раз.')
        await callback.answer()
        return

    await update_language(user['user_id'], language)
    await log_event(user['user_id'], 'language_selected', metadata={'language': language})

    await callback.message.answer('Выберите район Алматы:', reply_markup=district_keyboard())
    await callback.answer()
