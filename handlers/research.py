from __future__ import annotations

import json

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.connection import get_supabase
from database.queries import first, run_db
from keyboards.menu_keyboard import main_menu_keyboard
from services.action_plan_service import send_action_plan_reminders
from services.admin_service import is_admin
from services.analytics_service import log_event
from services.experiment_service import GROUP_DESCRIPTIONS, assign_experiment_group, count_by_experiment_group, update_behavior_segment
from services.civic_readiness_service import compute_and_save_readiness, format_readiness_report
from services.district_report_service import build_district_problem_report, format_district_problem_report
from services.nudge_tracking_service import nudge_report_data
from services.report_service import build_metrics_export_zip, format_breakdown
from services.user_service import require_user
from states.research_states import ResearchSurveyStates

router = Router()

PRE_QUESTIONS = [
    'Я знаю, где искать городские инициативы своего района.',
    'Мне понятно, как можно поддержать городскую инициативу.',
    'Мне удобно оставлять предложения по улучшению городской среды.',
    'Я готов(а) участвовать в обсуждении инициатив своего района.',
]

SUS_QUESTIONS = [
    'Я бы часто пользовался этим ботом.',
    'Бот показался мне излишне сложным.',
    'Ботом было легко пользоваться.',
    'Мне понадобилась бы помощь специалиста, чтобы пользоваться ботом.',
    'Функции бота были хорошо связаны между собой.',
    'В боте было слишком много несогласованности.',
    'Большинство людей быстро научились бы пользоваться этим ботом.',
    'Бот показался мне неудобным в использовании.',
    'Я чувствовал(а) себя уверенно при использовании бота.',
    'Мне нужно было многое изучить, прежде чем начать пользоваться ботом.',
]


def likert_keyboard() -> object:
    builder = InlineKeyboardBuilder()
    for value in range(1, 6):
        builder.button(text=str(value), callback_data=f'research_answer:{value}')
    builder.adjust(5)
    return builder.as_markup()


def survey_intro(survey_type: str) -> str:
    if survey_type == 'pre':
        return (
            '<b>Мини-анкета до использования бота</b>\n\n'
            'Она нужна для оценки исходной готовности пользователя к гражданскому участию.\n'
            'Оцените каждое утверждение от 1 до 5, где 1 — не согласен, 5 — полностью согласен.'
        )
    return (
        '<b>SUS-анкета после использования бота</b>\n\n'
        'Она нужна для оценки удобства интерфейса.\n'
        'Оцените каждое утверждение от 1 до 5, где 1 — не согласен, 5 — полностью согласен.'
    )


def calculate_sus(answers: list[int]) -> float | None:
    if len(answers) != 10:
        return None
    score = 0
    for idx, value in enumerate(answers, start=1):
        if idx % 2 == 1:
            score += value - 1
        else:
            score += 5 - value
    return round(score * 2.5, 2)


async def save_survey(user_id: int, survey_type: str, answers: list[int], sus_score: float | None = None) -> None:
    payload = {
        'user_id': user_id,
        'survey_type': survey_type,
        'answers': {f'q{i + 1}': value for i, value in enumerate(answers)},
        'sus_score': sus_score,
    }

    def op():
        return get_supabase().table('usability_surveys').insert(payload).execute()

    await run_db(op)


async def start_research_survey(message: Message, state: FSMContext, survey_type: str) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user['user_id'], f'{survey_type}_survey_started')

    questions = PRE_QUESTIONS if survey_type == 'pre' else SUS_QUESTIONS
    await state.clear()
    await state.set_state(ResearchSurveyStates.answering)
    await state.update_data(survey_type=survey_type, index=0, answers=[])
    await message.answer(survey_intro(survey_type), parse_mode='HTML')
    await message.answer(f'1/{len(questions)}. {questions[0]}', reply_markup=likert_keyboard())


@router.message(Command('pre_survey'))
async def pre_survey(message: Message, state: FSMContext) -> None:
    await start_research_survey(message, state, 'pre')


@router.message(Command('post_survey'))
async def post_survey(message: Message, state: FSMContext) -> None:
    await start_research_survey(message, state, 'post_sus')


@router.message(F.text == 'Мини-анкета')
async def mini_survey_menu(message: Message, state: FSMContext) -> None:
    builder = InlineKeyboardBuilder()
    builder.button(text='До использования', callback_data='start_research_survey:pre')
    builder.button(text='После использования / SUS', callback_data='start_research_survey:post_sus')
    builder.adjust(1)
    await message.answer(
        'Выберите тип анкеты для исследования:\n\n'
        '1. До использования — исходная готовность участвовать.\n'
        '2. После использования — удобство интерфейса по SUS.',
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data.startswith('start_research_survey:'))
async def start_research_survey_callback(callback: CallbackQuery, state: FSMContext) -> None:
    survey_type = callback.data.split(':', 1)[1]
    user = await require_user(callback.from_user.id, callback.from_user.username)
    if user:
        await log_event(user['user_id'], f'{survey_type}_survey_started')
    questions = PRE_QUESTIONS if survey_type == 'pre' else SUS_QUESTIONS
    await state.clear()
    await state.set_state(ResearchSurveyStates.answering)
    await state.update_data(survey_type=survey_type, index=0, answers=[])
    await callback.message.answer(survey_intro(survey_type), parse_mode='HTML')
    await callback.message.answer(f'1/{len(questions)}. {questions[0]}', reply_markup=likert_keyboard())
    await callback.answer()


@router.callback_query(ResearchSurveyStates.answering, F.data.startswith('research_answer:'))
async def research_answer(callback: CallbackQuery, state: FSMContext) -> None:
    score = int(callback.data.split(':', 1)[1])
    data = await state.get_data()
    survey_type = data.get('survey_type', 'pre')
    answers = list(data.get('answers', []))
    index = int(data.get('index', 0))
    answers.append(score)

    questions = PRE_QUESTIONS if survey_type == 'pre' else SUS_QUESTIONS
    next_index = index + 1

    if next_index < len(questions):
        await state.update_data(index=next_index, answers=answers)
        await callback.message.answer(f'{next_index + 1}/{len(questions)}. {questions[next_index]}', reply_markup=likert_keyboard())
        await callback.answer()
        return

    user = await require_user(callback.from_user.id, callback.from_user.username)
    sus_score = calculate_sus(answers) if survey_type == 'post_sus' else None
    if user:
        await save_survey(user['user_id'], survey_type, answers, sus_score)
        await log_event(user['user_id'], f'{survey_type}_survey_completed', metadata={'sus_score': sus_score, 'answers': answers})

    await state.clear()
    if sus_score is not None:
        await callback.message.answer(
            f'Спасибо! SUS Score: <b>{sus_score}</b> из 100.\n\n'
            'Этот показатель можно использовать в разделе тестирования диссертации.',
            parse_mode='HTML',
            reply_markup=main_menu_keyboard(),
        )
    else:
        await callback.message.answer(
            'Спасибо! Ответы сохранены. Эти данные можно сравнить с post/SUS-анкетой после использования бота.',
            reply_markup=main_menu_keyboard(),
        )
    await callback.answer()


@router.message(Command('my_segment'))
@router.message(F.text == 'Мой поведенческий профиль')
async def my_segment(message: Message) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if not user:
        await message.answer('Не удалось найти пользователя. Попробуйте /start.')
        return

    group = await assign_experiment_group(user)
    segment, metrics = await update_behavior_segment(user['user_id'])
    await message.answer(
        '<b>Ваш цифровой поведенческий профиль в MVP</b>\n\n'
        f'Экспериментальная группа: <b>{group}</b>\n'
        f'Описание группы: {GROUP_DESCRIPTIONS.get(group, "-")}\n\n'
        f'Поведенческий сегмент: <b>{segment}</b>\n\n'
        '<b>Метрики:</b>\n'
        + '\n'.join(f'{key}: {value}' for key, value in sorted(metrics.items())),
        parse_mode='HTML',
    )


@router.message(Command('nudge_report'))
async def nudge_report(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer('Эта команда доступна только администратору.')
        return

    data = await nudge_report_data()
    group_counts = await count_by_experiment_group()
    group_lines = '\n'.join(f"{item['experiment_group']}: {item['users']}" for item in group_counts) or 'нет данных'

    await message.answer(
        '<b>Nudge Report</b>\n\n'
        f"Всего показов: {data['total']}\n"
        f"Целевых действий: {data['clicked']}\n"
        f"Пропусков: {data['skipped']}\n"
        f"Nudge Response Rate: {data['response_rate']}%\n"
        f"Nudge Skip Rate: {data['skip_rate']}%\n\n"
        f"<b>Пользователи по экспериментальным группам:</b>\n{group_lines}\n\n"
        f"{format_breakdown('По типам nudge', data['by_type'])}\n\n"
        f"{format_breakdown('По экспериментальным группам', data['by_group'])}",
        parse_mode='HTML',
    )


@router.message(Command('export_metrics'))
async def export_metrics(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer('Эта команда доступна только администратору.')
        return

    await message.answer('Готовлю CSV-экспорт метрик...')
    payload = await build_metrics_export_zip()
    file = BufferedInputFile(payload, filename='civic_bot_research_metrics.zip')
    await message.answer_document(file, caption='CSV-экспорт: user_events, nudge_exposures, feedback, votes, surveys, segments и reminder_logs.')


@router.message(Command('run_action_plans_now'))
async def run_action_plans_now(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer('Эта команда доступна только администратору.')
        return
    result = await send_action_plan_reminders(message.bot)
    await message.answer(
        '<b>Ручной запуск implementation-intention напоминаний</b>\n\n'
        f"Проверено: {result['checked']}\n"
        f"Отправлено: {result['sent']}\n"
        f"Ошибок: {result['failed']}",
        parse_mode='HTML',
    )


@router.message(Command('readiness_score'))
@router.message(F.text == 'Мой индекс')
async def readiness_score(message: Message) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if not user:
        await message.answer('Не удалось найти пользователя. Попробуйте /start.')
        return
    result = await compute_and_save_readiness(user['user_id'])
    await log_event(user['user_id'], 'readiness_score_opened', metadata={'score': result.get('score')})
    await message.answer(format_readiness_report(result), parse_mode='HTML')


@router.message(Command('district_report'))
@router.message(F.text == 'Отчёт района')
async def district_report(message: Message) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if not user:
        await message.answer('Не удалось найти пользователя. Попробуйте /start.')
        return
    district_id = user.get('district_id')
    if not district_id:
        await message.answer('Сначала выберите район через /start или “Изменить район”.')
        return
    report = await build_district_problem_report(district_id)
    await log_event(user['user_id'], 'district_report_opened', metadata={'district_id': district_id})
    await message.answer(format_district_problem_report(report), parse_mode='HTML')


@router.message(Command('admin_brief'))
async def admin_brief(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer('Эта команда доступна только администратору.')
        return

    # Формируем краткий brief по району админа, если он выбран, иначе просим выбрать район.
    user = await require_user(message.from_user.id, message.from_user.username)
    district_id = user.get('district_id') if user else None
    if not district_id:
        await message.answer('Для brief выберите район через /start или “Изменить район”, затем повторите /admin_brief.')
        return

    report = await build_district_problem_report(district_id)
    await message.answer(
        '<b>Admin Brief: районная аналитика для принятия решений</b>\n\n'
        + format_district_problem_report(report),
        parse_mode='HTML',
    )
