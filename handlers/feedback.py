from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from keyboards.category_keyboard import category_keyboard, category_name_by_id
from keyboards.menu_keyboard import main_menu_keyboard
from services.analytics_service import log_event
from services.feedback_service import create_feedback
from services.experiment_service import update_behavior_segment
from services.nudge_service import get_nudge
from services.user_service import require_user
from states.feedback_states import FeedbackStates

router = Router()


@router.message(F.text == 'Оставить предложение')
async def feedback_start(message: Message, state: FSMContext) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user['user_id'], 'feedback_started')
    await state.clear()
    await state.set_state(FeedbackStates.choosing_category)
    await message.answer('Выберите категорию предложения:', reply_markup=category_keyboard())


@router.callback_query(F.data.startswith('feedback_initiative:'))
async def feedback_from_initiative(callback: CallbackQuery, state: FSMContext) -> None:
    initiative_id = int(callback.data.split(':', 1)[1])
    user = await require_user(callback.from_user.id, callback.from_user.username)
    if user:
        await log_event(user['user_id'], 'feedback_started', initiative_id=initiative_id)
        await log_event(
            user['user_id'],
            'nudge_action_clicked',
            initiative_id=initiative_id,
            metadata={'nudge_type': 'reminder', 'action': 'feedback_clicked'},
        )
    await state.clear()
    await state.update_data(initiative_id=initiative_id)
    await state.set_state(FeedbackStates.choosing_category)
    await callback.message.answer('Выберите категорию мнения:', reply_markup=category_keyboard())
    await callback.answer()


@router.callback_query(FeedbackStates.choosing_category, F.data.startswith('category:'))
async def feedback_category(callback: CallbackQuery, state: FSMContext) -> None:
    category_id = int(callback.data.split(':', 1)[1])
    await state.update_data(category_id=category_id)
    await state.set_state(FeedbackStates.writing_text)
    category_name = category_name_by_id(category_id)
    await callback.message.answer(
        f'Категория: {category_name}\n\n'
        'Напишите ваше предложение. Постарайтесь кратко описать проблему и желаемое решение.'
    )
    await callback.answer()


@router.message(FeedbackStates.writing_text)
async def feedback_text(message: Message, state: FSMContext) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if not user:
        await message.answer('Не удалось найти пользователя. Попробуйте /start.')
        await state.clear()
        return

    data = await state.get_data()
    category_id = data.get('category_id')
    initiative_id = data.get('initiative_id')
    feedback = await create_feedback(
        user_id=user['user_id'],
        district_id=user.get('district_id'),
        category_id=category_id,
        feedback_text=message.text,
        initiative_id=initiative_id,
    )
    await log_event(user['user_id'], 'feedback_submitted', initiative_id=initiative_id, metadata={'feedback_id': feedback.get('feedback_id') if feedback else None})
    await update_behavior_segment(user['user_id'])
    nudge, _ = await get_nudge('feedback', language=user.get('language', 'ru'), user_id=user['user_id'])
    await message.answer(
        f'{nudge}\n\nОно будет учтено при анализе пользовательских инициатив.',
        reply_markup=main_menu_keyboard(),
    )
    await state.clear()
