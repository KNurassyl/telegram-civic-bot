from __future__ import annotations

from database.connection import get_supabase
from database.queries import first, rows, run_db


READINESS_LEVELS = [
    (0, 24, 'low', 'Низкая готовность: пользователь только знакомится с ботом.'),
    (25, 49, 'basic', 'Базовая готовность: пользователь начал навигацию, но редко совершает действия.'),
    (50, 74, 'engaged', 'Средняя готовность: пользователь проявляет интерес и уже совершает действия.'),
    (75, 100, 'active', 'Высокая готовность: пользователь активно участвует в сценариях бота.'),
]


def _level(score: int) -> tuple[str, str]:
    for min_value, max_value, code, description in READINESS_LEVELS:
        if min_value <= score <= max_value:
            return code, description
    return 'unknown', 'Уровень не определён.'


async def _count_events(user_id: int, event_type: str) -> int:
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


async def _count_table(table: str, user_id: int) -> int:
    def op():
        return (
            get_supabase()
            .table(table)
            .select('*', count='exact')
            .eq('user_id', user_id)
            .execute()
        )

    response = await run_db(op)
    return int(getattr(response, 'count', 0) or 0)


async def get_user_readiness_metrics(user_id: int) -> dict:
    def user_op():
        return get_supabase().table('users').select('*').eq('user_id', user_id).limit(1).execute()

    user = first(await run_db(user_op)) or {}

    metrics = {
        'has_language': 1 if user.get('language') else 0,
        'has_district': 1 if user.get('district_id') else 0,
        'initiative_views': await _count_events(user_id, 'initiative_viewed'),
        'initiative_list_views': await _count_events(user_id, 'initiatives_list_viewed'),
        'votes': await _count_table('votes', user_id),
        'feedback': await _count_table('feedback', user_id),
        'survey_completed': await _count_events(user_id, 'survey_completed'),
        'nudge_clicked': await _count_events(user_id, 'nudge_action_clicked'),
        'nudge_skipped': await _count_events(user_id, 'nudge_skipped'),
        'unknown_intent': await _count_events(user_id, 'unknown_intent'),
        'action_plans': await _count_table('user_action_plans', user_id),
    }
    return metrics


def calculate_civic_readiness_score(metrics: dict) -> dict:
    positive = 0
    positive += 5 if metrics.get('has_language') else 0
    positive += 10 if metrics.get('has_district') else 0
    positive += 10 if metrics.get('initiative_list_views', 0) > 0 else 0
    positive += 15 if metrics.get('initiative_views', 0) > 0 else 0
    positive += 20 if metrics.get('votes', 0) > 0 else 0
    positive += 25 if metrics.get('feedback', 0) > 0 else 0
    positive += 10 if metrics.get('survey_completed', 0) > 0 else 0
    positive += 10 if metrics.get('nudge_clicked', 0) > 0 else 0
    positive += 5 if metrics.get('action_plans', 0) > 0 else 0

    penalty = 0
    penalty += 10 if metrics.get('unknown_intent', 0) >= 2 else 0
    penalty += 5 if metrics.get('nudge_skipped', 0) >= 2 else 0

    score = max(0, min(100, positive - penalty))
    level, level_description = _level(score)

    if score < 25:
        next_step = 'Выберите район и откройте список инициатив.'
    elif score < 50:
        next_step = 'Откройте карточку инициативы и изучите, почему она важна для вашего района.'
    elif score < 75:
        next_step = 'Поддержите инициативу или оставьте короткое мнение.'
    else:
        next_step = 'Продолжайте участвовать: проходите опросы и оставляйте предложения по району.'

    return {
        'score': score,
        'level': level,
        'level_description': level_description,
        'next_step': next_step,
        'metrics': metrics,
    }


async def compute_and_save_readiness(user_id: int) -> dict:
    metrics = await get_user_readiness_metrics(user_id)
    result = calculate_civic_readiness_score(metrics)

    payload = {
        'user_id': user_id,
        'score': result['score'],
        'level': result['level'],
        'metrics': result['metrics'],
        'explanation': result['level_description'],
    }

    def insert_op():
        return get_supabase().table('civic_readiness_scores').insert(payload).execute()

    await run_db(insert_op)

    def update_user_op():
        return (
            get_supabase()
            .table('users')
            .update({'civic_readiness_score': result['score'], 'last_readiness_at': 'now()'})
            .eq('user_id', user_id)
            .execute()
        )

    await run_db(update_user_op)
    return result


def format_readiness_report(result: dict) -> str:
    metrics = result.get('metrics', {})
    lines = [
        '<b>Индекс готовности к гражданскому участию</b>',
        '',
        f"<b>Score:</b> {result.get('score', 0)}/100",
        f"<b>Уровень:</b> {result.get('level')}",
        result.get('level_description', ''),
        '',
        '<b>Что учтено:</b>',
        f"— просмотры инициатив: {metrics.get('initiative_views', 0)}",
        f"— поддержки инициатив: {metrics.get('votes', 0)}",
        f"— предложения: {metrics.get('feedback', 0)}",
        f"— завершённые опросы: {metrics.get('survey_completed', 0)}",
        f"— реакции на nudge: {metrics.get('nudge_clicked', 0)}",
        f"— пропуски nudge: {metrics.get('nudge_skipped', 0)}",
        '',
        f"<b>Следующий необязательный шаг:</b> {result.get('next_step')}",
    ]
    return '\n'.join(lines)
