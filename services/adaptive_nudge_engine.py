from __future__ import annotations

from datetime import date, datetime

from services.civic_readiness_service import compute_and_save_readiness
from services.experiment_service import update_behavior_segment


NUDGE_DESCRIPTIONS = {
    'personalization': 'Подсказка выбрана, потому что инициативы связаны с выбранным районом пользователя.',
    'simplification': 'Подсказка выбрана, чтобы снизить ощущение сложности и показать простой следующий шаг.',
    'social_norm': 'Подсказка выбрана, потому что по инициативе уже есть реальные действия пользователей в MVP.',
    'reminder': 'Подсказка выбрана, потому что срок участия приближается.',
    'commitment': 'Подсказка выбрана, потому что пользователь уже сделал небольшой шаг и может перейти к следующему необязательному действию.',
    'freedom_of_choice': 'Подсказка выбрана, чтобы подчеркнуть свободу выбора и отсутствие давления.',
    'feedback_loop': 'Подсказка выбрана, чтобы показать пользователю видимый результат его действия.',
    'information': 'Подсказка выбрана, чтобы дать больше контекста перед действием.',
}


def _days_left(deadline_value: str | None) -> int | None:
    if not deadline_value:
        return None
    try:
        deadline_date = datetime.strptime(str(deadline_value), '%Y-%m-%d').date()
        return (deadline_date - date.today()).days
    except Exception:
        return None


async def select_adaptive_nudge(
    user: dict,
    initiative: dict,
    action_count: int = 0,
    district_category_feedback: int = 0,
) -> dict:
    user_id = user['user_id']
    readiness = await compute_and_save_readiness(user_id)
    segment, metrics = await update_behavior_segment(user_id)
    days_left = _days_left(initiative.get('deadline'))

    nudge_type = 'information'
    reason = 'Пользователь изучает инициативу, поэтому сначала показывается нейтральная информационная подсказка.'
    uses_real_data = False

    if metrics.get('nudge_skipped', 0) >= 2:
        nudge_type = 'freedom_of_choice'
        message = 'Вы можете выбрать только те инициативы, которые действительно важны для вас. Любой шаг можно пропустить.'
        reason = 'Пользователь уже пропускал подсказки, поэтому бот снижает давление и подчёркивает свободу выбора.'
    elif days_left is not None and 0 <= days_left <= 3:
        nudge_type = 'reminder'
        message = f'До завершения участия осталось {days_left} дн. Можно поддержать инициативу сейчас или вернуться позже.'
        reason = 'Срок участия близок, поэтому выбран механизм reminder/salience.'
    elif metrics.get('survey_completed', 0) > 0 and metrics.get('feedback', 0) == 0:
        nudge_type = 'commitment'
        message = 'Вы уже выбрали важное направление в опросе. Следующий необязательный шаг — оставить короткое предложение.'
        reason = 'Пользователь уже сделал малое действие, поэтому выбран механизм последовательного вовлечения.'
    elif action_count > 0:
        nudge_type = 'social_norm'
        message = f'По этой инициативе уже есть {action_count} действий пользователей в рамках MVP. Вы можете добавить своё мнение или пропустить шаг.'
        reason = 'Есть реальные действия пользователей, поэтому можно этично показать социальную норму.'
        uses_real_data = True
    elif readiness.get('score', 0) < 50:
        nudge_type = 'simplification'
        message = 'Можно начать с самого простого шага: открыть объяснение инициативы или поддержать её одним нажатием.'
        reason = 'Индекс готовности пока невысокий, поэтому выбран механизм упрощения выбора.'
    elif district_category_feedback > 0:
        nudge_type = 'personalization'
        message = f'В вашем районе по похожей теме уже есть {district_category_feedback} предложений. Эта инициатива может быть релевантной для вашей городской среды.'
        reason = 'Есть районные данные по похожей категории, поэтому выбран механизм персонализации.'
        uses_real_data = True
    elif segment == 'active_participant':
        nudge_type = 'feedback_loop'
        message = 'Вы уже проявляли активность. Каждое действие помогает точнее понять интерес жителей к инициативам района.'
        reason = 'Пользователь активен, поэтому выбран механизм обратной связи и видимости результата.'
    else:
        message = 'Изучите инициативу и выберите удобное действие: поддержать, оставить мнение, напомнить позже или пропустить.'

    return {
        'nudge_type': nudge_type,
        'message': message,
        'reason': reason,
        'description': NUDGE_DESCRIPTIONS.get(nudge_type, ''),
        'readiness': readiness,
        'segment': segment,
        'metrics': metrics,
        'uses_real_data': uses_real_data,
        'days_left': days_left,
    }


def format_explainable_nudge(context: dict) -> str:
    readiness = context.get('readiness', {})
    metrics = context.get('metrics', {})
    return (
        '<b>Почему бот показал эту подсказку?</b>\n\n'
        f"<b>Выбранный механизм:</b> {context.get('nudge_type')}\n"
        f"<b>Объяснение:</b> {context.get('description')}\n\n"
        f"<b>Причина выбора:</b> {context.get('reason')}\n\n"
        f"<b>Civic Readiness Score:</b> {readiness.get('score', 0)}/100\n"
        f"<b>Поведенческий сегмент:</b> {context.get('segment')}\n\n"
        '<b>Учитывались данные:</b>\n'
        f"— просмотры инициатив: {metrics.get('initiative_views', 0)}\n"
        f"— поддержки: {metrics.get('votes', 0)}\n"
        f"— предложения: {metrics.get('feedback', 0)}\n"
        f"— реакции на nudge: {metrics.get('nudge_clicked', 0)}\n"
        f"— пропуски nudge: {metrics.get('nudge_skipped', 0)}\n\n"
        'Это explainable nudge: пользователь может понять, почему система выбрала именно такую подсказку.'
    )
