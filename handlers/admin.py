from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from keyboards.category_keyboard import CATEGORIES
from keyboards.district_keyboard import DISTRICTS
from services.admin_service import get_stats, is_admin
from services.feedback_service import list_recent_feedback
from services.initiative_service import create_initiative
from services.reminder_service import get_reminder_stats, send_deadline_reminders
from states.admin_states import AddInitiativeStates

router = Router()


async def ensure_admin(message: Message) -> bool:
    if not is_admin(message.from_user.id):
        await message.answer('Эта команда доступна только администратору.')
        return False
    return True


@router.message(Command('admin'))
async def admin_menu(message: Message) -> None:
    if not await ensure_admin(message):
        return
    await message.answer(
        'Админ-панель:\n'
        '/add_initiative — добавить инициативу\n'
        '/list_feedback — посмотреть предложения\n'
        '/stats — статистика\n'
        '/reminder_stats — статистика автоматических напоминаний\n'
        '/run_reminders_now — запустить автоматические напоминания вручную\n'
        '/nudge_stats — статистика nudge-механизмов\n'
        '/nudge_report — расширенный отчёт по nudge-экспериментам\n'
        '/export_metrics — выгрузить CSV-данные исследования\n'
        '/admin_brief — аналитический brief по району\n'
        '/district_report — отчёт по выбранному району\n'
        '/readiness_score — индекс готовности пользователя\n'
        '/run_action_plans_now — отправить запланированные пользователем напоминания'
    )


@router.message(Command('stats'))
async def stats(message: Message) -> None:
    if not await ensure_admin(message):
        return
    data = await get_stats()
    counts = data.get('counts', {})
    text = (
        '<b>Статистика MVP</b>\n\n'
        f"Пользователи: {data['users']}\n"
        f"Предложения: {data['feedback']}\n"
        f"События: {data['events']}\n\n"
        f"Completion Rate: {data['completion_rate']}%\n"
        f"Initiative View Rate: {data['initiative_view_rate']}%\n"
        f"Feedback Submission Rate: {data['feedback_submission_rate']}%\n"
        f"Unknown Intent Rate: {data['unknown_intent_rate']}%\n"
        f"OpenAI Usage Rate: {data['openai_usage_rate']}%\n"
        f"Fallback Usage Rate: {data['fallback_usage_rate']}%\n\n"
        '<b>События:</b>\n' + '\n'.join(f'{k}: {v}' for k, v in sorted(counts.items()))
    )
    await message.answer(text, parse_mode='HTML')


@router.message(Command('list_feedback'))
async def list_feedback(message: Message) -> None:
    if not await ensure_admin(message):
        return
    items = await list_recent_feedback(limit=10)
    if not items:
        await message.answer('Пока нет предложений.')
        return
    chunks = []
    for item in items:
        district = (item.get('districts') or {}).get('name_ru', 'район не указан')
        chunks.append(
            f"#{item.get('feedback_id')} | {district} | {item.get('rule_category') or 'без категории'}\n"
            f"{item.get('feedback_text')}"
        )
    await message.answer('\n\n'.join(chunks))


@router.message(Command('reminder_stats'))
async def reminder_stats(message: Message) -> None:
    if not await ensure_admin(message):
        return
    data = await get_reminder_stats()
    status_lines = '\n'.join(f'{k}: {v}' for k, v in sorted(data.get('status_counts', {}).items())) or 'пока нет данных'
    await message.answer(
        '<b>Статистика автоматических напоминаний</b>\n\n'
        f"Всего записей: {data['total']}\n"
        f"Отправлено: {data['sent']}\n"
        f"Ошибок: {data['failed']}\n"
        f"Success Rate: {data['success_rate']}%\n\n"
        f"<b>По статусам:</b>\n{status_lines}",
        parse_mode='HTML',
    )


@router.message(Command('run_reminders_now'))
async def run_reminders_now(message: Message) -> None:
    if not await ensure_admin(message):
        return
    await message.answer('Запускаю проверку инициатив и отправку автоматических напоминаний...')
    result = await send_deadline_reminders(message.bot)
    await message.answer(
        '<b>Результат ручного запуска напоминаний</b>\n\n'
        f"Проверено инициатив: {result['checked_initiatives']}\n"
        f"Проверено пользователей: {result['checked_users']}\n"
        f"Отправлено: {result['sent']}\n"
        f"Пропущено как дубликат: {result['skipped_duplicate']}\n"
        f"Ошибок отправки: {result['failed']}",
        parse_mode='HTML',
    )


@router.message(Command('add_initiative'))
async def add_initiative_start(message: Message, state: FSMContext) -> None:
    if not await ensure_admin(message):
        return
    await state.clear()
    await state.set_state(AddInitiativeStates.title)
    await message.answer('Введите название инициативы:')


@router.message(AddInitiativeStates.title)
async def add_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text)
    await state.set_state(AddInitiativeStates.short_description)
    await message.answer('Введите краткое описание:')


@router.message(AddInitiativeStates.short_description)
async def add_short_description(message: Message, state: FSMContext) -> None:
    await state.update_data(short_description=message.text)
    await state.set_state(AddInitiativeStates.full_description)
    await message.answer('Введите полное описание:')


@router.message(AddInitiativeStates.full_description)
async def add_full_description(message: Message, state: FSMContext) -> None:
    await state.update_data(full_description=message.text)
    district_list = '\n'.join(f'{i}. {name}' for i, name in DISTRICTS)
    await state.set_state(AddInitiativeStates.district)
    await message.answer(f'Введите номер района:\n{district_list}')


@router.message(AddInitiativeStates.district)
async def add_district(message: Message, state: FSMContext) -> None:
    if not message.text.isdigit() or int(message.text) not in dict(DISTRICTS):
        await message.answer('Введите корректный номер района.')
        return
    await state.update_data(district_id=int(message.text))
    category_list = '\n'.join(f'{i}. {name}' for i, name in CATEGORIES)
    await state.set_state(AddInitiativeStates.category)
    await message.answer(f'Введите номер категории:\n{category_list}')


@router.message(AddInitiativeStates.category)
async def add_category(message: Message, state: FSMContext) -> None:
    if not message.text.isdigit() or int(message.text) not in dict(CATEGORIES):
        await message.answer('Введите корректный номер категории.')
        return
    await state.update_data(category_id=int(message.text))
    await state.set_state(AddInitiativeStates.status)
    await message.answer('Введите статус: active / voting / completed / archived')


@router.message(AddInitiativeStates.status)
async def add_status(message: Message, state: FSMContext) -> None:
    status = message.text.strip().lower()
    if status not in {'active', 'voting', 'completed', 'archived'}:
        await message.answer('Допустимые статусы: active, voting, completed, archived')
        return
    await state.update_data(status=status)
    await state.set_state(AddInitiativeStates.deadline)
    await message.answer('Введите deadline в формате YYYY-MM-DD:')


@router.message(AddInitiativeStates.deadline)
async def add_deadline(message: Message, state: FSMContext) -> None:
    try:
        datetime.strptime(message.text.strip(), '%Y-%m-%d')
    except ValueError:
        await message.answer('Неверный формат. Пример: 2026-06-30')
        return
    await state.update_data(deadline=message.text.strip())
    await state.set_state(AddInitiativeStates.official_url)
    await message.answer('Введите official_url или напишите - если ссылки нет:')


@router.message(AddInitiativeStates.official_url)
async def add_official_url(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    url = message.text.strip()
    data['official_url'] = None if url == '-' else url
    created = await create_initiative(data)
    await state.clear()
    if created:
        await message.answer(f"Инициатива добавлена: {created.get('title')}")
    else:
        await message.answer('Не удалось добавить инициативу. Проверьте Supabase и повторите.')
