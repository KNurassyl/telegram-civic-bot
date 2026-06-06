from __future__ import annotations

from database.connection import get_supabase
from database.queries import first, run_db

PRESSURE_WORDS = [
    'обязан', 'обязаны', 'должен', 'должны', 'стыдно', 'нельзя не', 'все уже',
    'вы обязаны', 'иначе', 'срочно проголосуйте', 'немедленно', 'без вариантов',
]

ETHICAL_PRINCIPLES = {
    'freedom_of_choice': 'Пользователь должен иметь возможность пропустить действие.',
    'truthful_social_norm': 'Социальная норма должна основываться на реальных данных.',
    'low_pressure': 'Формулировка не должна давить, пугать или вызывать чувство вины.',
    'transparency': 'Пользователь может открыть объяснение, почему подсказка была показана.',
    'privacy': 'Подсказка не должна раскрывать персональные данные других пользователей.',
}


def validate_nudge_message(
    nudge_type: str,
    message: str,
    has_skip_option: bool = True,
    uses_real_data: bool = False,
    has_explanation_option: bool = True,
) -> dict:
    text = (message or '').lower()
    issues: list[str] = []

    if not has_skip_option:
        issues.append('Нет возможности пропустить действие.')

    if nudge_type == 'social_norm' and not uses_real_data:
        issues.append('Социальная норма не подтверждена данными.')

    if any(word in text for word in PRESSURE_WORDS):
        issues.append('Обнаружены слова давления или принуждения.')

    if not has_explanation_option:
        issues.append('Нет возможности объяснить пользователю причину показа подсказки.')

    passed = len(issues) == 0
    return {
        'passed': passed,
        'issues': issues,
        'principles': ETHICAL_PRINCIPLES,
        'pressure_level': 'low' if passed else 'medium',
    }


async def save_ethical_check(
    user_id: int | None,
    initiative_id: int | None,
    nudge_type: str,
    screen: str,
    message: str,
    check: dict,
    has_skip_option: bool = True,
    uses_real_data: bool = False,
) -> int | None:
    payload = {
        'user_id': user_id,
        'initiative_id': initiative_id,
        'nudge_type': nudge_type,
        'screen': screen,
        'passed': check.get('passed', False),
        'has_skip_option': has_skip_option,
        'uses_real_data': uses_real_data,
        'pressure_level': check.get('pressure_level'),
        'issues': check.get('issues', []),
        'message_preview': message[:500],
    }

    def op():
        return get_supabase().table('ethical_nudge_checks').insert(payload).execute()

    saved = first(await run_db(op))
    return saved.get('check_id') if saved else None


async def run_and_save_ethical_check(
    user_id: int | None,
    initiative_id: int | None,
    nudge_type: str,
    screen: str,
    message: str,
    has_skip_option: bool = True,
    uses_real_data: bool = False,
) -> dict:
    check = validate_nudge_message(
        nudge_type=nudge_type,
        message=message,
        has_skip_option=has_skip_option,
        uses_real_data=uses_real_data,
        has_explanation_option=True,
    )
    check_id = await save_ethical_check(
        user_id=user_id,
        initiative_id=initiative_id,
        nudge_type=nudge_type,
        screen=screen,
        message=message,
        check=check,
        has_skip_option=has_skip_option,
        uses_real_data=uses_real_data,
    )
    check['check_id'] = check_id
    return check


def format_ethical_check(check: dict, nudge_type: str) -> str:
    status = '✅ Пройдена' if check.get('passed') else '⚠️ Есть замечания'
    issues = check.get('issues') or []
    issue_text = 'нет' if not issues else '\n'.join(f'— {item}' for item in issues)

    return (
        '<b>Этическая проверка nudge-подсказки</b>\n\n'
        f'<b>Тип:</b> {nudge_type}\n'
        f'<b>Статус:</b> {status}\n'
        f'<b>Уровень давления:</b> {check.get("pressure_level", "low")}\n\n'
        '<b>Проверяемые принципы:</b>\n'
        '— есть возможность пропустить;\n'
        '— нет давления и чувства вины;\n'
        '— социальная норма не выдумывается;\n'
        '— пользователь может открыть объяснение;\n'
        '— не раскрываются персональные данные.\n\n'
        f'<b>Замечания:</b>\n{issue_text}'
    )
