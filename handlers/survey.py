from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from keyboards.category_keyboard import category_id_by_name, category_keyboard
from keyboards.common import yes_no_keyboard
from keyboards.menu_keyboard import main_menu_keyboard
from services.analytics_service import log_event
from services.experiment_service import assign_experiment_group
from services.nudge_tracking_service import create_nudge_exposure, mark_nudge_clicked, mark_nudge_skipped
from services.user_service import require_user
from states.feedback_states import FeedbackStates
from states.survey_states import SurveyStates

router = Router()

SURVEY_OPTIONS = ['Освещение', 'Озеленение', 'Детские площадки', 'Тротуары', 'Безопасность', 'Другое']


def survey_keyboard():
    builder = InlineKeyboardBuilder()
    for option in SURVEY_OPTIONS:
        builder.button(text=option, callback_data=f'survey_answer:{option}')
    builder.adjust(1)
    return builder.as_markup()


@router.message(F.text == 'Пройти опрос')
async def survey_start(message: Message, state: FSMContext) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user['user_id'], 'survey_started')
    await state.set_state(SurveyStates.choosing_answer)
    await message.answer('Какое направление благоустройства в вашем районе наиболее важно?', reply_markup=survey_keyboard())


@router.callback_query(SurveyStates.choosing_answer, F.data.startswith('survey_answer:'))
async def survey_answer(callback: CallbackQuery, state: FSMContext) -> None:
    answer = callback.data.split(':', 1)[1]
    user = await require_user(callback.from_user.id, callback.from_user.username)
    if user:
        group = await assign_experiment_group(user)
        await log_event(user['user_id'], 'survey_completed', metadata={'answer': answer})
        await create_nudge_exposure(
            user_id=user['user_id'],
            nudge_type='commitment',
            screen='survey_after_answer',
            experiment_group=group,
            metadata={'survey_answer': answer},
        )
    await state.update_data(survey_answer=answer)
    await state.set_state(SurveyStates.asking_details)
    await callback.message.answer('Хотите оставить подробное предложение по этой теме?', reply_markup=yes_no_keyboard(prefix='survey_details'))
    await callback.answer()


@router.callback_query(SurveyStates.asking_details, F.data.startswith('survey_details:'))
async def survey_details(callback: CallbackQuery, state: FSMContext) -> None:
    answer = callback.data.split(':', 1)[1]
    data = await state.get_data()
    if answer == 'yes':
        survey_answer_value = data.get('survey_answer', 'Другое')
        category_id = category_id_by_name(survey_answer_value) or 8
        await state.clear()
        await state.update_data(category_id=category_id)
        await state.set_state(FeedbackStates.writing_text)
        user = await require_user(callback.from_user.id, callback.from_user.username)
        if user:
            await mark_nudge_clicked(user['user_id'], 'survey_to_feedback', nudge_type='commitment')
        await callback.message.answer(
            'Вы уже выбрали важное направление. Следующий необязательный шаг — описать проблему в вашем районе.\n\n'
            'Напишите подробное предложение по выбранной теме:'
        )
    else:
        user = await require_user(callback.from_user.id, callback.from_user.username)
        if user:
            await mark_nudge_skipped(user['user_id'], nudge_type='commitment')
        await state.clear()
        await callback.message.answer('Спасибо за ответ! Вы можете вернуться к предложению позже.', reply_markup=main_menu_keyboard())
    await callback.answer()
