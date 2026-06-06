import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import get_settings
from database.connection import get_supabase
from database.queries import first, rows, run_db
from services.analytics_service import log_event
from services.nudge_tracking_service import create_nudge_exposure

logger = logging.getLogger(__name__)


REMINDER_TYPE_DEADLINE = 'deadline'


def days_until(deadline_value: str | date | None) -> int | None:
    """Return how many days are left until initiative deadline."""
    if not deadline_value:
        return None
    if isinstance(deadline_value, date):
        deadline_date = deadline_value
    else:
        try:
            deadline_date = datetime.strptime(str(deadline_value), '%Y-%m-%d').date()
        except ValueError:
            return None
    return (deadline_date - date.today()).days


def automatic_reminder_keyboard(initiative_id: int) -> InlineKeyboardMarkup:
    """Inline keyboard for automatic deadline reminders."""
    builder = InlineKeyboardBuilder()
    builder.button(text='🔎 Открыть инициативу', callback_data=f'initiative:{initiative_id}')
    builder.button(text='✅ Поддержать за 1 минуту', callback_data=f'support:{initiative_id}')
    builder.button(text='💬 Оставить мнение', callback_data=f'feedback_initiative:{initiative_id}')
    builder.button(text='⏭ Пропустить', callback_data=f'reminder_skip:{initiative_id}')
    builder.adjust(1)
    return builder.as_markup()


def build_deadline_reminder_text(initiative: dict[str, Any], days_left: int | None) -> str:
    """Create explicit nudge-reminder message.

    This message is intentionally designed as an ethical nudge:
    - it makes the deadline salient;
    - it simplifies the next action;
    - it preserves freedom of choice through the skip option.
    """
    title = initiative.get('title', 'Городская инициатива')
    short_description = initiative.get('short_description') or 'Описание инициативы доступно в карточке.'

    if days_left is None:
        deadline_line = 'Срок участия скоро завершится.'
    elif days_left == 0:
        deadline_line = 'Сегодня последний день участия.'
    elif days_left == 1:
        deadline_line = 'До завершения участия остался 1 день.'
    else:
        deadline_line = f'До завершения участия осталось {days_left} дня/дней.'

    return (
        '⏰ <b>Напоминание о городской инициативе</b>\n\n'
        f'<b>{title}</b>\n\n'
        f'{short_description}\n\n'
        f'⏳ <b>{deadline_line}</b>\n\n'
        '💡 <b>Nudge-механизм:</b> напоминание о сроке + упрощение выбора.\n'
        'Вы можете поддержать инициативу одним нажатием, оставить мнение или пропустить это сообщение.'
    )


async def get_due_initiatives() -> list[dict]:
    """Find active/voting initiatives whose deadline is close."""
    settings = get_settings()
    today = date.today()
    deadline_until = today + timedelta(days=settings.reminder_days_before)

    def op():
        return (
            get_supabase()
            .table('initiatives')
            .select('initiative_id,title,short_description,district_id,deadline,status,official_url')
            .in_('status', ['active', 'voting'])
            .gte('deadline', today.isoformat())
            .lte('deadline', deadline_until.isoformat())
            .order('deadline', desc=False)
            .execute()
        )

    return rows(await run_db(op, default=[]))


async def get_users_for_district(district_id: int | None) -> list[dict]:
    if not district_id:
        return []

    def op():
        return (
            get_supabase()
            .table('users')
            .select('user_id,telegram_id,language,district_id,experiment_group')
            .eq('district_id', district_id)
            .execute()
        )

    return rows(await run_db(op, default=[]))


async def reminder_was_sent(user_id: int, initiative_id: int, reminder_type: str = REMINDER_TYPE_DEADLINE) -> bool:
    """Avoid duplicate automatic reminders for the same user and initiative."""
    def op():
        return (
            get_supabase()
            .table('reminder_logs')
            .select('reminder_id')
            .eq('user_id', user_id)
            .eq('initiative_id', initiative_id)
            .eq('reminder_type', reminder_type)
            .limit(1)
            .execute()
        )

    return first(await run_db(op)) is not None


async def save_reminder_log(
    user_id: int,
    initiative_id: int,
    telegram_id: int,
    reminder_type: str,
    status: str,
    days_left: int | None,
    error_text: str | None = None,
) -> None:
    payload = {
        'user_id': user_id,
        'initiative_id': initiative_id,
        'telegram_id': telegram_id,
        'reminder_type': reminder_type,
        'status': status,
        'days_left': days_left,
        'error_text': error_text,
    }

    def op():
        return get_supabase().table('reminder_logs').insert(payload).execute()

    await run_db(op)


async def send_deadline_reminders(bot: Bot) -> dict[str, int]:
    """Send deadline reminders to users.

    This function is safe to call manually from /run_reminders_now
    and automatically from the background scheduler.
    """
    settings = get_settings()
    max_per_run = settings.reminder_max_per_run

    result = {
        'checked_initiatives': 0,
        'checked_users': 0,
        'sent': 0,
        'skipped_duplicate': 0,
        'failed': 0,
    }

    initiatives = await get_due_initiatives()
    result['checked_initiatives'] = len(initiatives)

    for initiative in initiatives:
        if result['sent'] >= max_per_run:
            break

        initiative_id = int(initiative['initiative_id'])
        district_id = initiative.get('district_id')
        days_left = days_until(initiative.get('deadline'))
        users = await get_users_for_district(district_id)
        result['checked_users'] += len(users)

        for user in users:
            if result['sent'] >= max_per_run:
                break

            user_id = int(user['user_id'])
            telegram_id = int(user['telegram_id'])

            if await reminder_was_sent(user_id, initiative_id):
                result['skipped_duplicate'] += 1
                continue

            try:
                await bot.send_message(
                    chat_id=telegram_id,
                    text=build_deadline_reminder_text(initiative, days_left),
                    reply_markup=automatic_reminder_keyboard(initiative_id),
                    parse_mode='HTML',
                )
                await save_reminder_log(
                    user_id=user_id,
                    initiative_id=initiative_id,
                    telegram_id=telegram_id,
                    reminder_type=REMINDER_TYPE_DEADLINE,
                    status='sent',
                    days_left=days_left,
                )
                await log_event(
                    user_id,
                    'automatic_reminder_sent',
                    initiative_id=initiative_id,
                    metadata={
                        'nudge_type': 'reminder',
                        'source': 'automatic_scheduler',
                        'days_left': days_left,
                    },
                )
                await create_nudge_exposure(
                    user_id=user_id,
                    initiative_id=initiative_id,
                    nudge_type='reminder',
                    screen='automatic_message',
                    experiment_group=str(user.get('experiment_group') or 'automatic'),
                    metadata={'days_left': days_left, 'source': 'automatic_scheduler'},
                )
                # Keep old metric compatible with previous MVP analytics.
                await log_event(
                    user_id,
                    'nudge_sent',
                    initiative_id=initiative_id,
                    metadata={
                        'type': 'reminder',
                        'source': 'automatic_scheduler',
                        'days_left': days_left,
                    },
                )
                result['sent'] += 1

            except (TelegramForbiddenError, TelegramBadRequest) as exc:
                logger.warning('Could not send reminder to telegram_id=%s: %s', telegram_id, exc)
                await save_reminder_log(
                    user_id=user_id,
                    initiative_id=initiative_id,
                    telegram_id=telegram_id,
                    reminder_type=REMINDER_TYPE_DEADLINE,
                    status='failed',
                    days_left=days_left,
                    error_text=str(exc)[:500],
                )
                await log_event(
                    user_id,
                    'automatic_reminder_error',
                    initiative_id=initiative_id,
                    metadata={'error': str(exc)[:500], 'days_left': days_left},
                )
                result['failed'] += 1

    return result


async def run_reminder_scheduler(bot: Bot) -> None:
    """Background loop for automatic reminders.

    Works together with long polling. No separate server or cron is required.
    """
    settings = get_settings()
    if not settings.reminders_enabled:
        logger.info('Automatic reminders are disabled. Set REMINDERS_ENABLED=true to enable them.')
        return

    await asyncio.sleep(settings.reminder_startup_delay_seconds)
    logger.info(
        'Automatic reminders enabled: check_interval=%s min, days_before=%s, max_per_run=%s',
        settings.reminder_check_interval_minutes,
        settings.reminder_days_before,
        settings.reminder_max_per_run,
    )

    while True:
        try:
            result = await send_deadline_reminders(bot)
            logger.info('Automatic reminder cycle finished: %s', result)
        except Exception as exc:
            logger.exception('Automatic reminder cycle failed: %s', exc)
        await asyncio.sleep(settings.reminder_check_interval_minutes * 60)


async def get_reminder_stats() -> dict[str, Any]:
    def op_logs():
        return get_supabase().table('reminder_logs').select('status,reminder_type,days_left').execute()

    logs = rows(await run_db(op_logs, default=[]))
    status_counts: dict[str, int] = {}
    for row in logs:
        status = row.get('status') or 'unknown'
        status_counts[status] = status_counts.get(status, 0) + 1

    sent = status_counts.get('sent', 0)
    failed = status_counts.get('failed', 0)
    total = len(logs)

    return {
        'total': total,
        'sent': sent,
        'failed': failed,
        'status_counts': status_counts,
        'success_rate': round(sent / total * 100, 2) if total else 0.0,
    }
