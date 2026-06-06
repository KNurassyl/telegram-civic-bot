from __future__ import annotations

from database.connection import get_supabase
from database.queries import first, rows, run_db

EXPERIMENT_GROUPS = [
    'control',
    'simplification',
    'social_norm',
    'reminder',
    'commitment',
    'personalization',
]

GROUP_DESCRIPTIONS = {
    'control': 'Обычная карточка инициативы без усиленного nudge-блока.',
    'simplification': 'Упрощение выбора: акцент на одном простом следующем действии.',
    'social_norm': 'Этическая социальная норма на основе фактической активности из базы.',
    'reminder': 'Напоминание о дедлайне и повышение заметности срока участия.',
    'commitment': 'Последовательное вовлечение после маленького действия пользователя.',
    'personalization': 'Персонализация по району, категории и поведению пользователя.',
}


def deterministic_group(user_id: int) -> str:
    return EXPERIMENT_GROUPS[user_id % len(EXPERIMENT_GROUPS)]


async def assign_experiment_group(user: dict | None) -> str:
    """Assign a stable experiment group for the user and save it to users."""
    if not user:
        return 'control'
    current = user.get('experiment_group')
    if current in EXPERIMENT_GROUPS:
        return current

    group = deterministic_group(int(user['user_id']))

    def op():
        return get_supabase().table('users').update({'experiment_group': group}).eq('user_id', user['user_id']).execute()

    await run_db(op)
    user['experiment_group'] = group
    return group


async def get_event_count(user_id: int, event_type: str) -> int:
    def op():
        return (
            get_supabase()
            .table('user_events')
            .select('event_id', count='exact')
            .eq('user_id', user_id)
            .eq('event_type', event_type)
            .execute()
        )

    response = await run_db(op)
    return int(getattr(response, 'count', 0) or 0)


async def get_user_behavior_metrics(user_id: int) -> dict[str, int]:
    event_types = [
        'initiative_viewed',
        'vote_support',
        'official_redirect',
        'feedback_submitted',
        'survey_completed',
        'nudge_action_clicked',
        'nudge_skipped',
        'unknown_intent',
    ]
    metrics: dict[str, int] = {}
    for event_type in event_types:
        metrics[event_type] = await get_event_count(user_id, event_type)
    metrics['vote_total'] = metrics.get('vote_support', 0) + metrics.get('official_redirect', 0)
    return metrics


def determine_segment(metrics: dict[str, int]) -> tuple[str, str]:
    initiative_views = metrics.get('initiative_viewed', 0)
    votes = metrics.get('vote_total', 0)
    feedback = metrics.get('feedback_submitted', 0)
    nudge_clicks = metrics.get('nudge_action_clicked', 0)
    nudge_skips = metrics.get('nudge_skipped', 0)

    if initiative_views == 0 and feedback == 0 and votes == 0:
        return 'new_user', 'Пользователь пока не прошёл ключевые сценарии участия.'
    if votes > 0 and feedback > 0:
        return 'active_participant', 'Пользователь и поддерживал инициативы, и отправлял предложения.'
    if feedback > 0 and votes == 0:
        return 'feedback_oriented', 'Пользователь чаще выражает мнение через предложения, чем через поддержку инициатив.'
    if initiative_views > 0 and votes == 0 and feedback == 0:
        return 'observer', 'Пользователь просматривает инициативы, но пока не совершает активных действий.'
    if nudge_clicks > nudge_skips and nudge_clicks > 0:
        return 'nudge_responsive', 'Пользователь реагирует на nudge-подсказки целевыми действиями.'
    if nudge_skips >= 2:
        return 'selective_user', 'Пользователь часто пропускает подсказки и нуждается в более мягком сценарии.'
    return 'participant', 'Пользователь совершает отдельные действия участия.'


async def update_behavior_segment(user_id: int) -> tuple[str, dict[str, int]]:
    metrics = await get_user_behavior_metrics(user_id)
    segment, reason = determine_segment(metrics)

    def update_user_op():
        return (
            get_supabase()
            .table('users')
            .update({'behavior_segment': segment, 'last_segmented_at': 'now()'})
            .eq('user_id', user_id)
            .execute()
        )

    def insert_segment_op():
        return (
            get_supabase()
            .table('user_segments')
            .insert({'user_id': user_id, 'segment': segment, 'reason': reason, 'metrics': metrics})
            .execute()
        )

    await run_db(update_user_op)
    await run_db(insert_segment_op)
    return segment, metrics


async def build_adaptive_nudge(user_id: int, experiment_group: str) -> str:
    metrics = await get_user_behavior_metrics(user_id)
    segment, _ = determine_segment(metrics)

    if segment == 'observer':
        return 'Адаптивная подсказка: вы можете сначала открыть “Почему это важно?”, а решение принять позже.'
    if segment == 'selective_user':
        return 'Адаптивная подсказка: выбирайте только те темы, которые действительно важны для вас. Любой шаг можно пропустить.'
    if segment == 'feedback_oriented':
        return 'Адаптивная подсказка: вы уже используете предложения как канал участия. Можно также поддержать близкую инициативу одним нажатием.'
    if segment == 'nudge_responsive':
        return 'Адаптивная подсказка: бот показывает короткие действия, потому что такой формат уже помог вам перейти к участию.'
    if experiment_group == 'control':
        return 'Контрольная группа: бот показывает базовую информацию без усиленной поведенческой подсказки.'
    return 'Адаптивная подсказка: бот подбирает способ вовлечения на основе ваших предыдущих действий в MVP.'


async def count_by_experiment_group() -> list[dict]:
    def op():
        return get_supabase().table('users').select('experiment_group').execute()

    data = rows(await run_db(op, default=[]))
    counts: dict[str, int] = {}
    for item in data:
        group = item.get('experiment_group') or 'unknown'
        counts[group] = counts.get(group, 0) + 1
    return [{'experiment_group': key, 'users': value} for key, value in sorted(counts.items())]
