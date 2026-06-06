from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.connection import get_supabase
from database.queries import run_db
from keyboards.menu_keyboard import main_menu_keyboard
from services.admin_service import is_admin
from services.analytics_service import log_event
from services.user_service import require_user

router = Router()


NUDGE_DEMOS = {
    'personalization': {
        'title': '📍 Персонализация',
        'normal': 'Посмотрите инициативы города.',
        'nudge': 'Вы выбрали свой район. Сначала бот показывает инициативы именно вашей городской среды.',
        'mechanism': 'Персонализация снижает информационный шум: пользователь видит не все проекты города, а релевантные инициативы своего района.',
        'metric': 'district_selected → initiatives_list_viewed',
    },
    'simplification': {
        'title': '💡 Упрощение выбора',
        'normal': 'Вы можете поддержать инициативу.',
        'nudge': 'Участие займет меньше минуты. Вы можете поддержать инициативу одним нажатием или пропустить этот шаг.',
        'mechanism': 'Упрощение снижает когнитивную нагрузку и делает действие понятным.',
        'metric': 'nudge_shown → nudge_action_clicked',
    },
    'social_norm': {
        'title': '👥 Этическая социальная норма',
        'normal': 'Другие жители участвуют.',
        'nudge': 'Бот показывает только фактическую активность из базы: сколько действий уже было по инициативе в рамках MVP. Если данных нет, ложная социальная норма не используется.',
        'mechanism': 'Социальная норма применяется этично: без выдуманных утверждений вроде “все уже проголосовали”.',
        'metric': 'votes + feedback по инициативе',
    },
    'reminder': {
        'title': '⏳ Напоминание о сроке',
        'normal': 'У инициативы есть срок участия.',
        'nudge': 'До завершения участия осталось несколько дней. Вы можете поддержать инициативу сейчас, оставить мнение или пропустить сообщение.',
        'mechanism': 'Reminder / salience делает дедлайн заметным и снижает вероятность забывания.',
        'metric': 'automatic_reminder_sent → nudge_action_clicked / nudge_skipped',
    },
    'commitment': {
        'title': '🧩 Последовательное вовлечение',
        'normal': 'Спасибо за прохождение опроса.',
        'nudge': 'Вы уже выбрали важное направление. Следующий необязательный шаг — кратко описать проблему в вашем районе.',
        'mechanism': 'После маленького действия пользователю предлагается следующий маленький шаг без давления.',
        'metric': 'survey_completed → feedback_started → feedback_submitted',
    },
    'feedback': {
        'title': '✅ Обратная связь',
        'normal': 'Предложение принято.',
        'nudge': 'Спасибо! Ваше предложение сохранено и будет учтено при анализе пользовательских инициатив.',
        'mechanism': 'Обратная связь повышает доверие: пользователь понимает, что действие зафиксировано системой.',
        'metric': 'feedback_submitted + nudge_sent',
    },
    'experiment_engine': {
        'title': '🧪 Experiment Engine',
        'normal': 'Все пользователи получают одинаковые сообщения.',
        'nudge': 'Пользователи распределяются по группам: control, simplification, social_norm, reminder, commitment, personalization.',
        'mechanism': 'Экспериментальный дизайн позволяет сравнить эффективность разных nudge-механизмов, а не только показать красивый текст.',
        'metric': 'conversion by experiment_group: initiative_viewed, vote_support, feedback_submitted',
    },
    'adaptive': {
        'title': '🧠 Adaptive Nudge',
        'normal': 'Бот показывает одинаковую подсказку всем.',
        'nudge': 'Бот учитывает поведение пользователя: наблюдатель, активный участник, feedback-oriented, selective user.',
        'mechanism': 'Подсказка адаптируется под цифровой поведенческий портрет пользователя.',
        'metric': 'behavior_segment + nudge_action_clicked',
    },
    'implementation_intention': {
        'title': '🗓 План участия',
        'normal': 'Вернитесь к инициативе позже.',
        'nudge': 'Пользователь сам выбирает: сегодня вечером, завтра или через 2 дня. Затем бот напоминает в выбранное время.',
        'mechanism': 'Implementation intention: заранее сформированное намерение повышает вероятность возврата к действию.',
        'metric': 'implementation_intention_created → planned_action_reminder_sent → support/feedback',
    },
    'dashboard': {
        'title': '📊 Nudge Dashboard',
        'normal': 'Статистика действий хранится в базе.',
        'nudge': 'Админ получает /nudge_report и /export_metrics для анализа показов, кликов, пропусков и response rate.',
        'mechanism': 'Nudge-модуль становится измеримым исследовательским компонентом, а не набором сообщений.',
        'metric': 'nudge_exposures + user_events + CSV export',
    },
    'freedom': {
        'title': '⏭ Свобода выбора',
        'normal': 'Нажмите кнопку действия.',
        'nudge': 'Пользователь может поддержать, узнать подробнее, оставить мнение или пропустить шаг.',
        'mechanism': 'Этичность nudge: бот не принуждает и не ограничивает выбор пользователя.',
        'metric': 'nudge_skipped / nudge_shown',
    },
}


def nudge_demo_keyboard():
    builder = InlineKeyboardBuilder()
    for key, item in NUDGE_DEMOS.items():
        builder.button(text=item['title'], callback_data=f'nudge_demo:{key}')
    builder.button(text='🏠 Главное меню', callback_data='main_menu')
    builder.adjust(1)
    return builder.as_markup()


@router.message(Command('nudge_demo'))
@router.message(F.text == 'Nudge-механизмы')
async def show_nudge_demo(message: Message) -> None:
    user = await require_user(message.from_user.id, message.from_user.username)
    if user:
        await log_event(user['user_id'], 'nudge_demo_opened')

    await message.answer(
        '<b>Демонстрация nudge-механизмов</b>\n\n'
        'В этом разделе видно, какие элементы теории подталкивания реализованы в боте.\n\n'
        'Каждый механизм имеет:\n'
        '1) обычное сообщение;\n'
        '2) nudge-сообщение;\n'
        '3) поведенческий механизм;\n'
        '4) метрику оценки.\n\n'
        'Выберите механизм:',
        reply_markup=nudge_demo_keyboard(),
        parse_mode='HTML',
    )


@router.callback_query(F.data.startswith('nudge_demo:'))
async def show_nudge_demo_item(callback: CallbackQuery) -> None:
    key = callback.data.split(':', 1)[1]
    item = NUDGE_DEMOS.get(key)
    user = await require_user(callback.from_user.id, callback.from_user.username)

    if user:
        await log_event(
            user['user_id'],
            'nudge_shown',
            metadata={'nudge_type': key, 'screen': 'nudge_demo'},
        )

    if not item:
        await callback.answer('Механизм не найден')
        return

    text = (
        f"<b>{item['title']}</b>\n\n"
        f"<b>Обычное сообщение:</b>\n{item['normal']}\n\n"
        f"<b>Nudge-сообщение:</b>\n{item['nudge']}\n\n"
        f"<b>Механизм:</b>\n{item['mechanism']}\n\n"
        f"<b>Как измеряется:</b>\n{item['metric']}"
    )

    await callback.message.answer(text, reply_markup=nudge_demo_keyboard(), parse_mode='HTML')
    await callback.answer()


async def count_event(event_type: str) -> int:
    def op():
        return (
            get_supabase()
            .table('user_events')
            .select('event_id', count='exact')
            .eq('event_type', event_type)
            .execute()
        )

    response = await run_db(op)
    return int(getattr(response, 'count', 0) or 0)


@router.message(Command('nudge_stats'))
async def nudge_stats(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer('Эта команда доступна только администратору.')
        return

    shown = await count_event('nudge_shown')
    clicked = await count_event('nudge_action_clicked')
    skipped = await count_event('nudge_skipped')
    demo_opened = await count_event('nudge_demo_opened')
    sent = await count_event('nudge_sent')
    reminders = await count_event('automatic_reminder_sent')

    response_rate = round(clicked / shown * 100, 2) if shown else 0
    skip_rate = round(skipped / shown * 100, 2) if shown else 0

    await message.answer(
        '<b>Статистика nudge-механизмов</b>\n\n'
        f'nudge_demo_opened: {demo_opened}\n'
        f'nudge_sent: {sent}\n'
        f'nudge_shown: {shown}\n'
        f'nudge_action_clicked: {clicked}\n'
        f'nudge_skipped: {skipped}\n'
        f'automatic_reminder_sent: {reminders}\n\n'
        f'<b>Nudge Response Rate:</b> {response_rate}%\n'
        f'<b>Nudge Skip Rate:</b> {skip_rate}%',
        parse_mode='HTML',
    )
