from aiogram import Router
from aiogram.types import Message

from keyboards.district_keyboard import district_keyboard
from keyboards.menu_keyboard import main_menu_keyboard
from services.analytics_service import log_event
from services.intent_service import classify_intent
from services.user_service import require_user
from states.feedback_states import FeedbackStates
from aiogram.fsm.context import FSMContext
from keyboards.category_keyboard import category_keyboard
from handlers.initiatives import show_initiatives
from handlers.survey import survey_keyboard
from states.survey_states import SurveyStates

router = Router()


@router.message()
async def free_text_router(message: Message, state: FSMContext) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    user_id = user.get('user_id') if user else None
    result = await classify_intent(message.text or '', user_id=user_id)
    intent = result.get('intent', 'unknown')

    if intent == 'show_initiatives':
        await show_initiatives(message, message.from_user.id, message.from_user.username)
        return

    if intent == 'leave_feedback':
        if user_id:
            await log_event(user_id, 'feedback_started', metadata={'from': 'free_text'})
        await state.set_state(FeedbackStates.choosing_category)
        await message.answer('Понял. Выберите категорию предложения:', reply_markup=category_keyboard())
        return

    if intent == 'change_district':
        await message.answer('Выберите район:', reply_markup=district_keyboard(prefix='district_change'))
        return

    if intent == 'survey':
        if user_id:
            await log_event(user_id, 'survey_started', metadata={'from': 'free_text'})
        await state.set_state(SurveyStates.choosing_answer)
        await message.answer('Какое направление благоустройства в вашем районе наиболее важно?', reply_markup=survey_keyboard())
        return

    if intent == 'help':
        if user_id:
            await log_event(user_id, 'help_opened', metadata={'from': 'free_text'})
        await message.answer(
            'Этот бот помогает выбрать район Алматы, посмотреть городские инициативы и оставить мнение или предложение.\n\n'
            'Начните с кнопки “Посмотреть инициативы”.',
            reply_markup=main_menu_keyboard(),
        )
        return

    if intent == 'status':
        await message.answer('В MVP статус предложений доступен администратору через /list_feedback. В следующей версии можно добавить личный кабинет пользователя.')
        return

    if user_id:
        await log_event(user_id, 'unknown_intent', metadata={'text_sample': (message.text or '')[:80]})
    await message.answer(
        'Я не совсем понял запрос. Вы можете воспользоваться кнопками меню или написать: “показать инициативы”, “оставить предложение”, “помощь”.',
        reply_markup=main_menu_keyboard(),
    )
