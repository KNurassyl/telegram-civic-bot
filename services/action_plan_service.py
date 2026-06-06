from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.connection import get_supabase
from database.queries import first, rows, run_db
from services.analytics_service import log_event
from services.nudge_tracking_service import create_nudge_exposure

logger = logging.getLogger(__name__)


def action_plan_keyboard(initiative_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='Сегодня вечером', callback_data=f'plan_time:{initiative_id}:evening')
    builder.button(text='Завтра', callback_data=f'plan_time:{initiative_id}:tomorrow')
    builder.button(text='Через 2 дня', callback_data=f'plan_time:{initiative_id}:two_days')
    builder.button(text='Не напоминать', callback_data=f'plan_time:{initiative_id}:no')
    builder.adjust(1)
    return builder.as_markup()


def planned_at_for_choice(choice: str) -> datetime | None:
    now = datetime.now()
    if choice == 'evening':
        planned = now.replace(hour=20, minute=0, second=0, microsecond=0)
        if planned <= now:
            planned = planned + timedelta(days=1)
        return planned
    if choice == 'tomorrow':
        return now + timedelta(days=1)
    if choice == 'two_days':
        return now + timedelta(days=2)
    return None


async def create_action_plan(user_id: int, initiative_id: int, choice: str, planned_action: str = 'return_to_initiative') -> dict | None:
    planned_at = planned_at_for_choice(choice)
    if planned_at is None:
        await log_event(user_id, 'implementation_intention_declined', initiative_id=initiative_id, metadata={'choice': choice})
        return None

    payload = {
        'user_id': user_id,
        'initiative_id': initiative_id,
        'planned_action': planned_action,
        'planned_at': planned_at.isoformat(timespec='seconds'),
        'status': 'planned',
        'metadata': {'choice': choice},
    }

    def op():
        return get_supabase().table('user_action_plans').insert(payload).execute()

    result = first(await run_db(op))
    await log_event(user_id, 'implementation_intention_created', initiative_id=initiative_id, metadata={'choice': choice, 'planned_at': payload['planned_at']})
    return result


async def get_due_action_plans(limit: int = 50) -> list[dict]:
    now = datetime.now().isoformat(timespec='seconds')

    def op():
        return (
            get_supabase()
            .table('user_action_plans')
            .select('*, users(telegram_id,language), initiatives(title,short_description)')
            .eq('status', 'planned')
            .lte('planned_at', now)
            .order('planned_at', desc=False)
            .limit(limit)
            .execute()
        )

    return rows(await run_db(op, default=[]))


async def update_plan_status(plan_id: int, status: str) -> None:
    payload: dict[str, Any] = {'status': status}
    if status in {'sent', 'completed'}:
        payload['completed_at'] = datetime.now().isoformat(timespec='seconds')

    def op():
        return get_supabase().table('user_action_plans').update(payload).eq('plan_id', plan_id).execute()

    await run_db(op)


def planned_action_keyboard(initiative_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='🔎 Открыть инициативу', callback_data=f'initiative:{initiative_id}')
    builder.button(text='✅ Поддержать за 1 минуту', callback_data=f'support:{initiative_id}')
    builder.button(text='💬 Оставить мнение', callback_data=f'feedback_initiative:{initiative_id}')
    builder.button(text='⏭ Пропустить', callback_data=f'reminder_skip:{initiative_id}')
    builder.adjust(1)
    return builder.as_markup()


async def send_action_plan_reminders(bot: Bot, max_per_run: int = 50) -> dict[str, int]:
    result = {'checked': 0, 'sent': 0, 'failed': 0}
    plans = await get_due_action_plans(limit=max_per_run)
    result['checked'] = len(plans)

    for plan in plans:
        plan_id = int(plan['plan_id'])
        user = plan.get('users') or {}
        initiative = plan.get('initiatives') or {}
        telegram_id = user.get('telegram_id')
        initiative_id = int(plan['initiative_id'])
        user_id = int(plan['user_id'])

        if not telegram_id:
            await update_plan_status(plan_id, 'failed')
            result['failed'] += 1
            continue

        text = (
            '⏰ <b>Вы сами запланировали вернуться к инициативе</b>\n\n'
            f"<b>{initiative.get('title', 'Городская инициатива')}</b>\n\n"
            f"{initiative.get('short_description', 'Описание инициативы доступно в карточке.')}\n\n"
            '💡 <b>Nudge-механизм:</b> implementation intention. '
            'Пользователь заранее выбрал удобное время для возврата к действию.'
        )

        try:
            await bot.send_message(
                chat_id=int(telegram_id),
                text=text,
                parse_mode='HTML',
                reply_markup=planned_action_keyboard(initiative_id),
            )
            await update_plan_status(plan_id, 'sent')
            await create_nudge_exposure(
                user_id=user_id,
                initiative_id=initiative_id,
                nudge_type='implementation_intention',
                screen='planned_action_reminder',
                experiment_group='planned',
                metadata={'plan_id': plan_id},
            )
            await log_event(user_id, 'planned_action_reminder_sent', initiative_id=initiative_id, metadata={'plan_id': plan_id})
            result['sent'] += 1
        except (TelegramForbiddenError, TelegramBadRequest) as exc:
            logger.warning('Could not send action plan reminder: %s', exc)
            await update_plan_status(plan_id, 'failed')
            await log_event(user_id, 'planned_action_reminder_error', initiative_id=initiative_id, metadata={'plan_id': plan_id, 'error': str(exc)[:500]})
            result['failed'] += 1

    return result


async def run_action_plan_scheduler(bot: Bot) -> None:
    # Runs independently from deadline reminders. Short interval is fine because only due planned actions are selected.
    while True:
        try:
            result = await send_action_plan_reminders(bot, max_per_run=20)
            if result['checked']:
                logger.info('Action plan reminder cycle finished: %s', result)
        except Exception as exc:
            logger.exception('Action plan reminder cycle failed: %s', exc)
        # Check every 5 minutes.
        import asyncio
        await asyncio.sleep(300)
