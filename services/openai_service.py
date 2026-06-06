import json
import logging
from typing import Any

from openai import AsyncOpenAI

from config import get_settings

logger = logging.getLogger(__name__)

ALLOWED_INTENTS = {
    'show_initiatives', 'leave_feedback', 'change_district', 'help',
    'vote', 'survey', 'status', 'unknown'
}

ALLOWED_CATEGORIES = {
    'Благоустройство', 'Озеленение', 'Освещение', 'Транспорт',
    'Детские площадки', 'Спортивные площадки', 'Санитария', 'Другое'
}


def _client() -> AsyncOpenAI | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def _json_call(system_prompt: str, user_text: str, fallback: dict[str, Any]) -> dict[str, Any]:
    client = _client()
    if client is None:
        return {**fallback, 'used_ai': False, 'error': 'OPENAI_API_KEY is empty'}

    try:
        settings = get_settings()
        response = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_text},
            ],
            response_format={'type': 'json_object'},
            temperature=0.2,
        )
        content = response.choices[0].message.content or '{}'
        data = json.loads(content)
        return {**data, 'used_ai': True}
    except Exception as exc:
        logger.exception('OpenAI call failed: %s', exc)
        return {**fallback, 'used_ai': False, 'error': str(exc)}


async def classify_intent_ai(text: str) -> dict[str, Any]:
    # Only user text is sent. No telegram_id, username or other identifiers.
    fallback = {'intent': 'unknown', 'confidence': 0.0, 'entities': {}}
    prompt = """
Ты классификатор интентов для Telegram-бота о городских инициативах Алматы.
Верни строго JSON без markdown.
Формат:
{"intent":"leave_feedback","confidence":0.92,"entities":{"district":"Алмалинский","category":"Освещение","topic":"установка фонарей"}}
Допустимые intent: show_initiatives, leave_feedback, change_district, help, vote, survey, status, unknown.
Если уверенность ниже 0.70, intent должен быть unknown.
"""
    result = await _json_call(prompt, text, fallback)
    intent = result.get('intent', 'unknown')
    confidence = float(result.get('confidence', 0.0) or 0.0)
    if intent not in ALLOWED_INTENTS or confidence < 0.70:
        result['intent'] = 'unknown'
    result['confidence'] = confidence
    result.setdefault('entities', {})
    return result


async def categorize_feedback_ai(text: str) -> dict[str, Any]:
    fallback = {'category': 'Другое', 'summary': '', 'tone': 'neutral'}
    prompt = """
Ты помощник для категоризации гражданских предложений по городской среде Алматы.
Верни строго JSON без markdown.
Формат:
{"category":"Освещение","summary":"Пользователь предлагает установить дополнительные фонари во дворе","tone":"neutral"}
Допустимые категории: Благоустройство, Озеленение, Освещение, Транспорт, Детские площадки, Спортивные площадки, Санитария, Другое.
Tone: positive, neutral, negative.
"""
    result = await _json_call(prompt, text, fallback)
    if result.get('category') not in ALLOWED_CATEGORIES:
        result['category'] = 'Другое'
    result.setdefault('summary', '')
    result.setdefault('tone', 'neutral')
    return result


async def simplify_initiative_ai(description: str) -> dict[str, Any]:
    fallback = {'short_explanation': description[:300]}
    prompt = """
Кратко и простыми словами объясни городскую инициативу для жителя.
Верни строго JSON: {"short_explanation":"..."}
Не добавляй манипуляций и давления.
"""
    result = await _json_call(prompt, description, fallback)
    result.setdefault('short_explanation', description[:300])
    return result


async def generate_nudge_ai(nudge_type: str, context: dict[str, Any]) -> dict[str, Any]:
    fallback = {'text': ''}
    prompt = """
Сгенерируй этичное nudge-сообщение для civic tech Telegram-бота.
Правила: не давить, не манипулировать, не использовать ложные социальные нормы, оставить свободу выбора.
Верни строго JSON: {"text":"..."}
"""
    safe_context = {'nudge_type': nudge_type, 'context': context}
    result = await _json_call(prompt, json.dumps(safe_context, ensure_ascii=False), fallback)
    result.setdefault('text', '')
    return result
